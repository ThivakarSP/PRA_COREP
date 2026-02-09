"""
Validator Module
Validates COREP data against regulatory rules and template requirements.
Checks consistency, completeness, and formula accuracy.
"""

import json
import os
import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ValidationResult:
    """Represents the result of a validation check."""
    rule_id: str
    description: str
    status: str  # 'ok', 'warning', 'error'
    message: str
    affected_rows: List[str] = field(default_factory=list)


@dataclass
class FieldValidation:
    """Validation status for a single field."""
    row_code: str
    status: str  # 'ok', 'warning', 'error'
    issues: List[str] = field(default_factory=list)


class Validator:
    """
    Validates COREP data against template rules.
    Checks formula consistency, completeness, and value constraints.
    """
    
    def __init__(self, template_path: Optional[str] = None):
        """Initialize validator with COREP template."""
        if template_path is None:
            template_path = os.path.join(
                os.path.dirname(__file__), '..', 'data', 'corep_c01_template.json'
            )
        
        self.template_path = Path(template_path)
        self.template = self._load_template()
        self.results: List[ValidationResult] = []
        self.field_validations: Dict[str, FieldValidation] = {}
        
    def _load_template(self) -> Dict:
        """Load COREP template from JSON file."""
        try:
            with open(self.template_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            raise FileNotFoundError(f"Template not found: {self.template_path}")
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid template JSON: {e}")
    
    def validate(self, fields: Dict) -> Tuple[List[ValidationResult], Dict[str, FieldValidation]]:
        """
        Run all validation checks on populated fields.
        
        Args:
            fields: Dictionary of row_code -> COREPField mappings
            
        Returns:
            Tuple of (validation results, field validations)
        """
        self.results = []
        self.field_validations = {
            code: FieldValidation(row_code=code, status='ok', issues=[])
            for code in fields
        }
        
        # Run validation checks
        self._check_template_rules(fields)
        self._check_formula_consistency(fields)
        self._check_completeness(fields)
        self._check_value_constraints(fields)
        self._check_sign_conventions(fields)
        
        return self.results, self.field_validations
    
    def _add_result(self, rule_id: str, description: str, status: str, 
                    message: str, affected_rows: List[str] = None) -> None:
        """Add a validation result and update affected field statuses."""
        result = ValidationResult(
            rule_id=rule_id,
            description=description,
            status=status,
            message=message,
            affected_rows=affected_rows or []
        )
        self.results.append(result)
        
        # Update field validations
        for row_code in (affected_rows or []):
            if row_code in self.field_validations:
                fv = self.field_validations[row_code]
                # Escalate status if needed
                if status == 'error' or (status == 'warning' and fv.status == 'ok'):
                    fv.status = status
                fv.issues.append(f"[{rule_id}] {message}")
    
    def _check_template_rules(self, fields: Dict) -> None:
        """Check validation rules defined in template."""
        validation_rules = self.template.get('validation_rules', [])
        
        for rule in validation_rules:
            rule_id = rule.get('id', 'UNKNOWN')
            description = rule.get('description', '')
            formula = rule.get('formula', '')
            severity = rule.get('severity', 'warning')
            
            # Parse and evaluate formula
            result = self._evaluate_rule(formula, fields)
            
            if result is False:
                self._add_result(
                    rule_id=rule_id,
                    description=description,
                    status=severity,
                    message=f"Validation failed: {description}",
                    affected_rows=self._extract_row_codes(formula)
                )
            elif result is None:
                # Could not evaluate - missing data
                self._add_result(
                    rule_id=f"{rule_id}_INCOMPLETE",
                    description=description,
                    status='warning',
                    message=f"Cannot validate: {description} - missing data",
                    affected_rows=self._extract_row_codes(formula)
                )
    
    def _evaluate_rule(self, formula: str, fields: Dict) -> Optional[bool]:
        """
        Evaluate a validation formula.
        
        Returns True if valid, False if invalid, None if cannot evaluate.
        """
        # Extract row references (row_XXX format)
        row_pattern = r'row_(\d{3})'
        row_codes = re.findall(row_pattern, formula)
        
        # Build evaluation context
        context = {}
        for row_code in row_codes:
            field = fields.get(row_code)
            if field is None:
                return None  # Missing field
            value = getattr(field, 'value', None)
            if value is None:
                return None  # Missing value
            context[f'row_{row_code}'] = value
        
        # Replace row references in formula
        eval_formula = formula
        for row_code in row_codes:
            eval_formula = eval_formula.replace(f'row_{row_code}', f"context['row_{row_code}']")
        
        try:
            result = eval(eval_formula, {'context': context}, {})
            return bool(result)
        except Exception:
            return None
    
    def _extract_row_codes(self, formula: str) -> List[str]:
        """Extract row codes from a formula string."""
        return re.findall(r'row_(\d{3})', formula)
    
    def _check_formula_consistency(self, fields: Dict) -> None:
        """Check that calculated totals match sum of components."""
        row_definitions = self.template.get('row_definitions', {})
        
        for row_code, row_def in row_definitions.items():
            if not row_def.get('is_total', False):
                continue
            
            children = row_def.get('children', [])
            if not children:
                continue
            
            field = fields.get(row_code)
            if field is None:
                continue
            
            # Sum children
            child_sum = 0.0
            missing_children = []
            
            for child_code in children:
                child_field = fields.get(child_code)
                if child_field and child_field.value is not None:
                    child_sum += child_field.value
                else:
                    missing_children.append(child_code)
            
            # Check if total matches
            if field.value is not None and abs(field.value - child_sum) > 0.01:
                self._add_result(
                    rule_id=f"FORMULA_{row_code}",
                    description=f"Formula check for row {row_code}",
                    status='error',
                    message=f"Row {row_code} value ({field.value:,.0f}) does not match sum of components ({child_sum:,.0f})",
                    affected_rows=[row_code] + children
                )
            
            if missing_children:
                self._add_result(
                    rule_id=f"INCOMPLETE_{row_code}",
                    description=f"Completeness check for row {row_code}",
                    status='warning',
                    message=f"Row {row_code} calculation incomplete - missing: {', '.join(missing_children)}",
                    affected_rows=[row_code] + missing_children
                )
    
    def _check_completeness(self, fields: Dict) -> None:
        """Check for missing required fields."""
        row_definitions = self.template.get('row_definitions', {})
        
        # Key fields that should typically be populated
        key_fields = ['010', '020', '030']  # Own Funds, Tier 1, CET1
        
        missing = []
        for row_code in key_fields:
            if row_code not in fields or fields[row_code].value is None:
                missing.append(row_code)
        
        if missing:
            self._add_result(
                rule_id="COMPLETENESS_KEY",
                description="Key fields completeness",
                status='warning',
                message=f"Key capital fields missing: {', '.join(missing)}",
                affected_rows=missing
            )
        
        # Check for any input fields
        input_count = sum(1 for f in fields.values() if not getattr(f, 'is_calculated', True))
        if input_count == 0:
            self._add_result(
                rule_id="COMPLETENESS_INPUT",
                description="Input data availability",
                status='error',
                message="No input data provided - all fields are calculated or empty",
                affected_rows=[]
            )
    
    def _check_value_constraints(self, fields: Dict) -> None:
        """Check value range constraints."""
        row_definitions = self.template.get('row_definitions', {})
        
        for row_code, field in fields.items():
            if field.value is None:
                continue
            
            row_def = row_definitions.get(row_code, {})
            is_negative = row_def.get('is_negative', False)
            
            # Capital instruments should be non-negative
            if row_def.get('input_type') in ['share_capital', 'share_premium', 'retained_earnings']:
                if field.value < 0:
                    self._add_result(
                        rule_id=f"RANGE_{row_code}",
                        description=f"Value range for row {row_code}",
                        status='error',
                        message=f"Row {row_code} ({row_def.get('name', '')}) should be non-negative, got {field.value:,.0f}",
                        affected_rows=[row_code]
                    )
            
            # Deduction fields should be negative or zero
            if is_negative and field.value > 0:
                self._add_result(
                    rule_id=f"SIGN_{row_code}",
                    description=f"Sign convention for row {row_code}",
                    status='warning',
                    message=f"Row {row_code} ({row_def.get('name', '')}) is a deduction but has positive value",
                    affected_rows=[row_code]
                )
    
    def _check_sign_conventions(self, fields: Dict) -> None:
        """Verify sign conventions for deductions."""
        row_definitions = self.template.get('row_definitions', {})
        
        deduction_rows = ['180', '200', '210', '220', '230', '240', '250', '260', '270', '340', '590']
        
        for row_code in deduction_rows:
            field = fields.get(row_code)
            if field and field.value is not None and field.value > 0:
                row_def = row_definitions.get(row_code, {})
                self._add_result(
                    rule_id=f"DEDUCTION_SIGN_{row_code}",
                    description=f"Deduction sign for row {row_code}",
                    status='warning',
                    message=f"Deduction row {row_code} should be negative (reported as positive {field.value:,.0f})",
                    affected_rows=[row_code]
                )
    
    def get_summary(self) -> Dict[str, Any]:
        """Get validation summary."""
        error_count = sum(1 for r in self.results if r.status == 'error')
        warning_count = sum(1 for r in self.results if r.status == 'warning')
        ok_count = sum(1 for fv in self.field_validations.values() if fv.status == 'ok')
        
        return {
            'total_checks': len(self.results),
            'errors': error_count,
            'warnings': warning_count,
            'fields_ok': ok_count,
            'fields_with_issues': len(self.field_validations) - ok_count,
            'overall_status': 'error' if error_count > 0 else ('warning' if warning_count > 0 else 'ok')
        }
    
    def format_results(self) -> str:
        """Format validation results for display."""
        if not self.results:
            return "All validations passed."
        
        lines = []
        
        # Group by status
        errors = [r for r in self.results if r.status == 'error']
        warnings = [r for r in self.results if r.status == 'warning']
        
        if errors:
            lines.append("ERRORS:")
            for r in errors:
                lines.append(f"  ❌ [{r.rule_id}] {r.message}")
        
        if warnings:
            lines.append("\nWARNINGS:")
            for r in warnings:
                lines.append(f"  ⚠️ [{r.rule_id}] {r.message}")
        
        return '\n'.join(lines)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert validation results to dictionary format."""
        return {
            'summary': self.get_summary(),
            'results': [
                {
                    'rule_id': r.rule_id,
                    'description': r.description,
                    'status': r.status,
                    'message': r.message,
                    'affected_rows': r.affected_rows
                }
                for r in self.results
            ],
            'field_validations': {
                code: {
                    'status': fv.status,
                    'issues': fv.issues
                }
                for code, fv in self.field_validations.items()
            }
        }
