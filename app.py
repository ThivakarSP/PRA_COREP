"""
PRA COREP Reporting Assistant
Flask web application for UK PRA COREP regulatory reporting.
"""

import json
import os
from datetime import datetime
from flask import Flask, render_template, request, jsonify, redirect, url_for

# Import library modules
from lib.corep_mapper import COREPMapper
from lib.rag_retriever import RAGRetriever
from lib.validator import Validator
from lib.audit_logger import AuditLogger

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key')

# Initialize modules
DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
TEMPLATE_PATH = os.path.join(DATA_DIR, 'corep_c01_template.json')
KB_PATH = os.path.join(DATA_DIR, 'regulatory_kb.json')


def load_template():
    """Load COREP template for display."""
    try:
        with open(TEMPLATE_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


@app.route('/')
def index():
    """Render the input form page."""
    template = load_template()
    return render_template('index.html', template=template)


@app.route('/process', methods=['POST'])
def process():
    """Process scenario input and generate COREP output."""
    try:
        # Get form data
        question = request.form.get('question', '')
        scenario = request.form.get('scenario', '')
        template_type = request.form.get('template_type', 'C_01.00')
        
        if not scenario.strip():
            return render_template('result.html', 
                                   error="Please provide scenario data.",
                                   question=question,
                                   scenario=scenario)
        
        # Initialize modules
        mapper = COREPMapper(TEMPLATE_PATH)
        retriever = RAGRetriever(KB_PATH)
        validator = Validator(TEMPLATE_PATH)
        auditor = AuditLogger(TEMPLATE_PATH, KB_PATH)
        
        # Parse scenario and map to COREP fields
        parsed_values = mapper.parse_scenario(scenario)
        fields = mapper.map_scenario(parsed_values)
        
        # Retrieve relevant regulatory text
        query = f"{question} {scenario}" if question else scenario
        regulatory_refs = retriever.retrieve(query, top_k=5)
        
        # Validate populated fields
        validation_results, field_validations = validator.validate(fields)
        
        # Generate audit trail
        audit_entries = auditor.generate_audit_trail(fields, regulatory_refs)
        
        # Prepare output
        template_output = mapper.get_template_output()
        summary = mapper.get_summary()
        validation_summary = validator.get_summary()
        
        # Identify missing information
        missing_info = _identify_missing_info(parsed_values, fields)
        
        return render_template('result.html',
                               question=question,
                               scenario=scenario,
                               template_type=template_type,
                               template_output=template_output,
                               summary=summary,
                               fields=fields,
                               parsed_values=parsed_values,
                               regulatory_refs=retriever.to_dict(regulatory_refs),
                               validation_summary=validation_summary,
                               validation_results=validator.to_dict(),
                               audit_trail=auditor.to_dict(),
                               missing_info=missing_info)
                               
    except Exception as e:
        return render_template('result.html',
                               error=f"Processing error: {str(e)}",
                               question=request.form.get('question', ''),
                               scenario=request.form.get('scenario', ''))


@app.route('/api/process', methods=['POST'])
def api_process():
    """API endpoint for JSON output."""
    try:
        data = request.get_json() or {}
        question = data.get('question', '')
        scenario = data.get('scenario', '')
        
        if not scenario:
            return jsonify({
                'success': False,
                'error': 'Scenario data is required'
            }), 400
        
        # Initialize modules
        mapper = COREPMapper(TEMPLATE_PATH)
        retriever = RAGRetriever(KB_PATH)
        validator = Validator(TEMPLATE_PATH)
        auditor = AuditLogger(TEMPLATE_PATH, KB_PATH)
        
        # Process
        parsed_values = mapper.parse_scenario(scenario)
        fields = mapper.map_scenario(parsed_values)
        
        query = f"{question} {scenario}" if question else scenario
        regulatory_refs = retriever.retrieve(query, top_k=5)
        
        validation_results, field_validations = validator.validate(fields)
        audit_entries = auditor.generate_audit_trail(fields, regulatory_refs)
        
        # Build response
        response = {
            'success': True,
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'input': {
                'question': question,
                'scenario': scenario
            },
            'parsed_values': parsed_values,
            'template_output': mapper.get_template_output(),
            'summary': mapper.get_summary(),
            'regulatory_references': retriever.to_dict(regulatory_refs),
            'validation': validator.to_dict(),
            'audit_trail': auditor.to_dict(),
            'missing_information': _identify_missing_info(parsed_values, fields)
        }
        
        return jsonify(response)
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/template')
def api_template():
    """Get template structure."""
    return jsonify(load_template())


@app.route('/api/knowledge-base')
def api_knowledge_base():
    """Get knowledge base contents."""
    try:
        with open(KB_PATH, 'r', encoding='utf-8') as f:
            return jsonify(json.load(f))
    except FileNotFoundError:
        return jsonify({'error': 'Knowledge base not found'}), 404


def _identify_missing_info(parsed_values: dict, fields: dict) -> list:
    """Identify missing information based on typical COREP requirements."""
    missing = []
    
    # Key CET1 components
    cet1_components = {
        'share_capital': 'Share capital (paid up capital instruments)',
        'share_premium': 'Share premium',
        'retained_earnings': 'Retained earnings',
        'accumulated_oci': 'Accumulated other comprehensive income',
    }
    
    # CET1 deductions
    cet1_deductions = {
        'intangible_assets': 'Intangible assets (including goodwill)',
        'deferred_tax_assets': 'Deferred tax assets',
    }
    
    # AT1 and T2
    other_capital = {
        'at1_instruments': 'Additional Tier 1 instruments',
        't2_instruments': 'Tier 2 instruments',
    }
    
    # Check what's missing
    for key, description in {**cet1_components, **cet1_deductions, **other_capital}.items():
        if key not in parsed_values:
            missing.append({
                'field': key,
                'description': description,
                'category': 'CET1 component' if key in cet1_components 
                           else ('CET1 deduction' if key in cet1_deductions 
                                 else 'Other capital')
            })
    
    return missing


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
