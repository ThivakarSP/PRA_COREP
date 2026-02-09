"""
COREP Mapper Module
Maps scenario values to COREP C 01.00 (Own Funds) template fields.
Applies regulatory formulas and tracks calculation sources.
"""

import json
import os
import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class COREPField:
    """Represents a COREP template field with value and metadata."""
    row_code: str
    column_code: str = "010"  # Amount column
    field_name: str = ""
    value: Optional[float] = None
    raw_value: Optional[float] = None  # Before any sign adjustments
    data_type: str = "monetary"
    unit: str = "GBP"
    source: str = ""  # Where the value came from
    calculation: str = ""  # Formula used if calculated
    crr_reference: str = ""  # CRR article reference
    is_calculated: bool = False
    is_negative: bool = False
    validation_status: str = "ok"  # ok, warning, error
    children: List[str] = field(default_factory=list)


class COREPMapper:
    """
    Maps scenario data to COREP C 01.00 Own Funds template.
    Handles input parsing, formula calculations, and field population.
    """
    
    # Input type to row code mapping
    INPUT_TYPE_MAP = {
        'share_capital': '050',
        'paid_up_capital': '050',
        'share_premium': '060',
        'retained_earnings': '130',
        'accumulated_oci': '140',
        'other_comprehensive_income': '140',
        'intangible_assets': '200',
        'goodwill': '200',
        'deferred_tax_assets': '210',
        'irb_shortfall': '220',
        'expected_loss': '220',
        'pension_assets': '230',
        'pension_fund': '230',
        'own_cet1_holdings': '240',
        'reciprocal_holdings': '250',
        'fse_holdings_non_significant': '260',
        'fse_holdings_significant': '270',
        'at1_instruments': '310',
        'at1_capital': '310',
        'at1_share_premium': '320',
        'at1_deductions': '340',
        't2_instruments': '540',
        't2_capital': '540',
        't2_share_premium': '550',
        't2_deductions': '590',
    }
    
    # Natural language patterns for value extraction
    VALUE_PATTERNS = [
        # "share capital = £50m" or "share capital: £50m"
        (r'(\w+(?:\s+\w+)?)\s*[=:]\s*[£$€]?\s*([\d,.]+)\s*(m|million|bn|billion|k|thousand)?', 'assignment'),
        # "£50m share capital" or "50 million in share capital"
        (r'[£$€]?\s*([\d,.]+)\s*(m|million|bn|billion|k|thousand)?\s+(?:in\s+)?(\w+(?:\s+\w+)?)', 'value_first'),
        # "share capital of £50m"
        (r'(\w+(?:\s+\w+)?)\s+of\s+[£$€]?\s*([\d,.]+)\s*(m|million|bn|billion|k|thousand)?', 'of_pattern'),
    ]
    
    def __init__(self, template_path: Optional[str] = None):
        """Initialize mapper with COREP template."""
        if template_path is None:
            template_path = os.path.join(
                os.path.dirname(__file__), '..', 'data', 'corep_c01_template.json'
            )
        
        self.template_path = Path(template_path)
        self.template = self._load_template()
        self.fields: Dict[str, COREPField] = {}
        self.input_values: Dict[str, float] = {}
        
    def _load_template(self) -> Dict:
        """Load COREP template from JSON file."""
        try:
            with open(self.template_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            raise FileNotFoundError(f"Template not found: {self.template_path}")
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid template JSON: {e}")
    
    def _normalize_value(self, value_str: str, multiplier_str: Optional[str] = None) -> float:
        """Convert string value to float with multiplier handling."""
        # Remove commas and spaces
        value_str = value_str.replace(',', '').replace(' ', '')
        
        try:
            value = float(value_str)
        except ValueError:
            return 0.0
        
        # Apply multiplier
        if multiplier_str:
            multiplier_str = multiplier_str.lower()
            if multiplier_str in ('m', 'million'):
                value *= 1_000_000
            elif multiplier_str in ('bn', 'billion'):
                value *= 1_000_000_000
            elif multiplier_str in ('k', 'thousand'):
                value *= 1_000
                
        return value
    
    def _normalize_field_name(self, field_name: str) -> str:
        """Normalize field name to match input type mapping."""
        field_name = field_name.lower().strip()
        field_name = field_name.replace('-', '_').replace(' ', '_')
        
        # Handle common variations
        variations = {
            'share_capital': ['share_capital', 'sharecapital', 'capital_instruments', 'paid_up_capital'],
            'share_premium': ['share_premium', 'sharepremium', 'premium'],
            'retained_earnings': ['retained_earnings', 'retainedearnings', 'retained_profit'],
            'accumulated_oci': ['accumulated_oci', 'oci', 'other_comprehensive_income'],
            'intangible_assets': ['intangible_assets', 'intangibles', 'intangible', 'goodwill'],
            'goodwill': ['goodwill'],
            'deferred_tax_assets': ['deferred_tax_assets', 'dta', 'deferred_tax'],
            'pension_assets': ['pension_assets', 'pension_fund', 'pension'],
            'at1_instruments': ['at1_instruments', 'at1', 'at1_capital', 'additional_tier_1'],
            't2_instruments': ['t2_instruments', 't2', 't2_capital', 'tier_2'],
        }
        
        for canonical, aliases in variations.items():
            if field_name in aliases:
                return canonical
                
        return field_name
    
    def parse_scenario(self, scenario_text: str) -> Dict[str, float]:
        """
        Parse natural language scenario text to extract values.
        
        Args:
            scenario_text: Natural language description of scenario values
            
        Returns:
            Dictionary mapping field types to values
        """
        values = {}
        
        for pattern, pattern_type in self.VALUE_PATTERNS:
            matches = re.finditer(pattern, scenario_text, re.IGNORECASE)
            
            for match in matches:
                if pattern_type == 'assignment':
                    field_name = match.group(1)
                    value_str = match.group(2)
                    multiplier = match.group(3) if len(match.groups()) > 2 else None
                elif pattern_type == 'value_first':
                    value_str = match.group(1)
                    multiplier = match.group(2) if len(match.groups()) > 1 else None
                    field_name = match.group(3) if len(match.groups()) > 2 else ''
                elif pattern_type == 'of_pattern':
                    field_name = match.group(1)
                    value_str = match.group(2)
                    multiplier = match.group(3) if len(match.groups()) > 2 else None
                else:
                    continue
                    
                normalized_name = self._normalize_field_name(field_name)
                value = self._normalize_value(value_str, multiplier)
                
                if normalized_name in self.INPUT_TYPE_MAP:
                    values[normalized_name] = value
                    
        return values
    
    def map_scenario(self, scenario: Dict[str, float]) -> Dict[str, COREPField]:
        """
        Map scenario values to COREP fields.
        
        Args:
            scenario: Dictionary of field_type -> value mappings
            
        Returns:
            Dictionary of row_code -> COREPField mappings
        """
        self.input_values = scenario.copy()
        self.fields = {}
        
        row_definitions = self.template.get('row_definitions', {})
        
        # First, populate input fields
        for field_type, value in scenario.items():
            row_code = self.INPUT_TYPE_MAP.get(field_type)
            if row_code and row_code in row_definitions:
                row_def = row_definitions[row_code]
                is_negative = row_def.get('is_negative', False)
                
                # Apply sign
                adjusted_value = -abs(value) if is_negative else value
                
                self.fields[row_code] = COREPField(
                    row_code=row_code,
                    field_name=row_def.get('name', ''),
                    value=adjusted_value,
                    raw_value=value,
                    source=f"User input: {field_type}",
                    crr_reference=row_def.get('crr_reference', ''),
                    is_calculated=False,
                    is_negative=is_negative,
                    children=row_def.get('children', [])
                )
        
        # Calculate aggregated fields (bottom-up)
        self._calculate_aggregates(row_definitions)
        
        return self.fields
    
    def _calculate_aggregates(self, row_definitions: Dict) -> None:
        """Calculate aggregate fields from components."""
        # Process in order of hierarchy (deepest first)
        # Order: 180 (CET1 deductions) -> 030 (CET1) -> 300 (AT1) -> 020 (T1) -> 530 (T2) -> 010 (Own Funds)
        
        calculation_order = ['180', '030', '300', '020', '530', '010']
        
        for row_code in calculation_order:
            if row_code not in row_definitions:
                continue
                
            row_def = row_definitions[row_code]
            children = row_def.get('children', [])
            
            if not children or not row_def.get('is_total', False):
                continue
            
            # Sum child values
            total = 0.0
            child_details = []
            
            for child_code in children:
                child_field = self.fields.get(child_code)
                if child_field and child_field.value is not None:
                    total += child_field.value
                    child_details.append(f"row_{child_code}={child_field.value:,.0f}")
            
            if child_details or row_code not in self.fields:
                is_negative = row_def.get('is_negative', False)
                
                self.fields[row_code] = COREPField(
                    row_code=row_code,
                    field_name=row_def.get('name', ''),
                    value=total,
                    raw_value=abs(total),
                    source="Calculated from components",
                    calculation=f"{' + '.join(child_details)}" if child_details else "No components provided",
                    crr_reference=row_def.get('crr_reference', ''),
                    is_calculated=True,
                    is_negative=is_negative,
                    children=children
                )
    
    def get_template_output(self) -> Dict[str, Any]:
        """
        Generate full template output with all populated fields.
        
        Returns:
            Dictionary containing template data and populated fields
        """
        return {
            'template_id': self.template.get('template_id', 'C_01.00'),
            'template_name': self.template.get('template_name', 'Own Funds'),
            'template_code': self.template.get('template_code', 'CA1'),
            'fields': {
                code: {
                    'row_code': field.row_code,
                    'column_code': field.column_code,
                    'field_name': field.field_name,
                    'value': field.value,
                    'formatted_value': f"£{field.value:,.0f}" if field.value is not None else None,
                    'source': field.source,
                    'calculation': field.calculation,
                    'crr_reference': field.crr_reference,
                    'is_calculated': field.is_calculated,
                    'validation_status': field.validation_status
                }
                for code, field in sorted(self.fields.items())
            },
            'raw_inputs': self.input_values
        }
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary of key capital metrics."""
        own_funds = self.fields.get('010')
        tier1 = self.fields.get('020')
        cet1 = self.fields.get('030')
        at1 = self.fields.get('300')
        tier2 = self.fields.get('530')
        
        return {
            'own_funds': own_funds.value if own_funds else None,
            'tier1_capital': tier1.value if tier1 else None,
            'cet1_capital': cet1.value if cet1 else None,
            'at1_capital': at1.value if at1 else None,
            'tier2_capital': tier2.value if tier2 else None,
            'populated_fields': len(self.fields),
            'calculated_fields': sum(1 for f in self.fields.values() if f.is_calculated),
            'input_fields': sum(1 for f in self.fields.values() if not f.is_calculated),
        }


def parse_and_map(scenario_text: str, template_path: Optional[str] = None) -> Tuple[Dict[str, COREPField], Dict[str, Any]]:
    """
    Convenience function to parse scenario text and map to COREP fields.
    
    Args:
        scenario_text: Natural language scenario description
        template_path: Optional path to template JSON
        
    Returns:
        Tuple of (fields dict, summary dict)
    """
    mapper = COREPMapper(template_path)
    parsed = mapper.parse_scenario(scenario_text)
    fields = mapper.map_scenario(parsed)
    return fields, mapper.get_summary()
