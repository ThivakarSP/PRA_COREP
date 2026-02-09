"""
Audit Logger Module
Generates comprehensive audit trails for COREP field population.
Links values to regulatory sources and documents calculation steps.
"""

import json
import os
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class AuditEntry:
    """Represents an audit trail entry for a single field."""
    row_code: str
    field_name: str
    value: Optional[float]
    timestamp: str
    source_type: str  # 'user_input', 'calculation', 'retrieved'
    source_detail: str
    regulatory_references: List[str] = field(default_factory=list)
    calculation_steps: List[str] = field(default_factory=list)
    confidence: str = 'high'  # 'high', 'medium', 'low'
    notes: List[str] = field(default_factory=list)


class AuditLogger:
    """
    Generates and manages audit trails for COREP submissions.
    Provides traceability from regulatory text to populated fields.
    """
    
    def __init__(self, template_path: Optional[str] = None, kb_path: Optional[str] = None):
        """Initialize audit logger."""
        base_path = os.path.dirname(__file__)
        
        if template_path is None:
            template_path = os.path.join(base_path, '..', 'data', 'corep_c01_template.json')
        if kb_path is None:
            kb_path = os.path.join(base_path, '..', 'data', 'regulatory_kb.json')
        
        self.template = self._load_json(template_path)
        self.knowledge_base = self._load_json(kb_path)
        self.entries: Dict[str, AuditEntry] = {}
        self.submission_id: str = ""
        self.generated_at: str = ""
        
    def _load_json(self, path: str) -> Dict:
        """Load JSON file."""
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}
    
    def generate_audit_trail(self, fields: Dict, 
                             regulatory_refs: Optional[List] = None,
                             submission_id: Optional[str] = None) -> Dict[str, AuditEntry]:
        """
        Generate audit trail for all populated fields.
        
        Args:
            fields: Dictionary of row_code -> COREPField mappings
            regulatory_refs: List of retrieved regulatory references
            submission_id: Optional identifier for the submission
            
        Returns:
            Dictionary of row_code -> AuditEntry mappings
        """
        self.generated_at = datetime.utcnow().isoformat() + 'Z'
        self.submission_id = submission_id or f"AUDIT_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        self.entries = {}
        
        row_definitions = self.template.get('row_definitions', {})
        
        for row_code, field_obj in fields.items():
            row_def = row_definitions.get(row_code, {})
            
            # Determine source type
            is_calculated = getattr(field_obj, 'is_calculated', False)
            source_type = 'calculation' if is_calculated else 'user_input'
            
            # Get regulatory references for this row
            reg_refs = self._get_regulatory_refs(row_code, row_def)
            
            # Build calculation steps if applicable
            calc_steps = []
            if is_calculated:
                calc_steps = self._build_calc_steps(row_code, field_obj, fields, row_def)
            
            # Determine confidence based on data completeness
            confidence = self._assess_confidence(row_code, field_obj, fields, row_def)
            
            # Create audit entry
            entry = AuditEntry(
                row_code=row_code,
                field_name=row_def.get('name', getattr(field_obj, 'field_name', '')),
                value=getattr(field_obj, 'value', None),
                timestamp=self.generated_at,
                source_type=source_type,
                source_detail=getattr(field_obj, 'source', 'Unknown'),
                regulatory_references=reg_refs,
                calculation_steps=calc_steps,
                confidence=confidence,
                notes=self._generate_notes(row_code, field_obj, row_def)
            )
            
            self.entries[row_code] = entry
        
        return self.entries
    
    def _get_regulatory_refs(self, row_code: str, row_def: Dict) -> List[str]:
        """Get regulatory references for a row."""
        refs = []
        
        # From template CRR reference
        crr_ref = row_def.get('crr_reference', '')
        if crr_ref:
            refs.append(f"CRR {crr_ref}")
        
        # From knowledge base
        articles = self.knowledge_base.get('articles', {})
        for article_id, article_data in articles.items():
            if row_code in article_data.get('corep_rows', []):
                refs.append(article_data.get('reference', article_id))
        
        return list(set(refs))  # Remove duplicates
    
    def _build_calc_steps(self, row_code: str, field_obj: Any, 
                          fields: Dict, row_def: Dict) -> List[str]:
        """Build calculation steps for a calculated field."""
        steps = []
        
        children = row_def.get('children', [])
        formula = row_def.get('formula', '')
        
        if formula:
            steps.append(f"Formula: {row_def.get('name', row_code)} = {formula}")
        
        if children:
            steps.append("Components:")
            for child_code in children:
                child_field = fields.get(child_code)
                if child_field:
                    child_name = getattr(child_field, 'field_name', child_code)
                    child_value = getattr(child_field, 'value', 0) or 0
                    steps.append(f"  Row {child_code} ({child_name}): {child_value:,.0f}")
        
        final_value = getattr(field_obj, 'value', None)
        if final_value is not None:
            steps.append(f"Result: {final_value:,.0f}")
        
        return steps
    
    def _assess_confidence(self, row_code: str, field_obj: Any, 
                          fields: Dict, row_def: Dict) -> str:
        """Assess confidence level of a field value."""
        is_calculated = getattr(field_obj, 'is_calculated', False)
        value = getattr(field_obj, 'value', None)
        
        if value is None:
            return 'low'
        
        if not is_calculated:
            return 'high'  # Direct user input
        
        # Check if all children have values
        children = row_def.get('children', [])
        if children:
            missing = sum(1 for c in children if c not in fields or fields[c].value is None)
            if missing == 0:
                return 'high'
            elif missing < len(children) / 2:
                return 'medium'
            else:
                return 'low'
        
        return 'medium'
    
    def _generate_notes(self, row_code: str, field_obj: Any, row_def: Dict) -> List[str]:
        """Generate notes for audit entry."""
        notes = []
        
        is_negative = row_def.get('is_negative', False)
        is_total = row_def.get('is_total', False)
        
        if is_negative:
            notes.append("This is a deduction field - value should be negative")
        
        if is_total:
            children = row_def.get('children', [])
            notes.append(f"Aggregated from {len(children)} component fields")
        
        if row_def.get('is_input', False):
            input_type = row_def.get('input_type', 'unknown')
            notes.append(f"Input type: {input_type}")
        
        return notes
    
    def get_entry(self, row_code: str) -> Optional[AuditEntry]:
        """Get audit entry for a specific row."""
        return self.entries.get(row_code)
    
    def format_entry(self, row_code: str) -> str:
        """Format a single audit entry for display."""
        entry = self.entries.get(row_code)
        if not entry:
            return f"No audit entry for row {row_code}"
        
        lines = [
            f"=== Audit Trail: Row {entry.row_code} ===",
            f"Field: {entry.field_name}",
            f"Value: {entry.value:,.0f}" if entry.value else "Value: Not provided",
            f"Confidence: {entry.confidence.upper()}",
            f"Source: {entry.source_type} - {entry.source_detail}",
            f"Timestamp: {entry.timestamp}",
        ]
        
        if entry.regulatory_references:
            lines.append("\nRegulatory References:")
            for ref in entry.regulatory_references:
                lines.append(f"  • {ref}")
        
        if entry.calculation_steps:
            lines.append("\nCalculation Details:")
            for step in entry.calculation_steps:
                lines.append(f"  {step}")
        
        if entry.notes:
            lines.append("\nNotes:")
            for note in entry.notes:
                lines.append(f"  • {note}")
        
        return '\n'.join(lines)
    
    def format_all(self) -> str:
        """Format all audit entries for display."""
        if not self.entries:
            return "No audit entries generated."
        
        lines = [
            f"AUDIT TRAIL - Submission ID: {self.submission_id}",
            f"Generated: {self.generated_at}",
            f"Total Fields: {len(self.entries)}",
            "=" * 50,
        ]
        
        for row_code in sorted(self.entries.keys()):
            lines.append(self.format_entry(row_code))
            lines.append("-" * 50)
        
        return '\n'.join(lines)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert audit trail to dictionary format."""
        return {
            'submission_id': self.submission_id,
            'generated_at': self.generated_at,
            'template_id': self.template.get('template_id', 'C_01.00'),
            'template_name': self.template.get('template_name', 'Own Funds'),
            'entries': {
                code: {
                    'row_code': entry.row_code,
                    'field_name': entry.field_name,
                    'value': entry.value,
                    'formatted_value': f"£{entry.value:,.0f}" if entry.value else None,
                    'timestamp': entry.timestamp,
                    'source_type': entry.source_type,
                    'source_detail': entry.source_detail,
                    'regulatory_references': entry.regulatory_references,
                    'calculation_steps': entry.calculation_steps,
                    'confidence': entry.confidence,
                    'notes': entry.notes
                }
                for code, entry in sorted(self.entries.items())
            },
            'statistics': {
                'total_entries': len(self.entries),
                'high_confidence': sum(1 for e in self.entries.values() if e.confidence == 'high'),
                'medium_confidence': sum(1 for e in self.entries.values() if e.confidence == 'medium'),
                'low_confidence': sum(1 for e in self.entries.values() if e.confidence == 'low'),
                'user_inputs': sum(1 for e in self.entries.values() if e.source_type == 'user_input'),
                'calculations': sum(1 for e in self.entries.values() if e.source_type == 'calculation'),
            }
        }
    
    def to_json(self, indent: int = 2) -> str:
        """Convert audit trail to JSON string."""
        return json.dumps(self.to_dict(), indent=indent)
