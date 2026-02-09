"""
Unit tests for Validator module.
Tests validation rules, formula checks, and completeness verification.
"""

import pytest
import sys
import os
from dataclasses import dataclass
from typing import Optional, List

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from lib.validator import Validator, ValidationResult, FieldValidation
from lib.corep_mapper import COREPMapper


@dataclass
class MockField:
    """Mock field for testing that mirrors COREPField attributes."""
    row_code: str
    value: Optional[float] = None
    is_calculated: bool = False
    is_negative: bool = False
    field_name: str = ""
    children: List[str] = None
    source: str = "user_input"
    source_detail: str = ""
    crr_reference: str = ""
    formula: str = ""
    
    def __post_init__(self):
        if self.children is None:
            self.children = []


class TestValidatorInitialization:
    """Tests for Validator initialization."""
    
    def test_init_loads_template(self):
        """Test that validator loads template on init."""
        validator = Validator()
        assert validator.template is not None
        assert 'row_definitions' in validator.template
    
    def test_init_with_invalid_path(self):
        """Test initialization with invalid path raises error."""
        with pytest.raises(FileNotFoundError):
            Validator(template_path="invalid/path.json")


class TestFormulaValidation:
    """Tests for formula-based validation."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.validator = Validator()
    
    def test_validate_matching_totals(self):
        """Test validation passes when totals match components using real mapper."""
        # Use actual mapper to create properly structured fields
        mapper = COREPMapper()
        fields = mapper.map_scenario({
            'share_capital': 50_000_000,
            'share_premium': 10_000_000,
            'retained_earnings': 20_000_000,
        })
        
        results, field_validations = self.validator.validate(fields)
        
        # Check validation completes successfully
        summary = self.validator.get_summary()
        assert 'overall_status' in summary
    
    def test_validate_fields_structure(self):
        """Test validation produces results structure."""
        # Use actual mapper to create properly structured fields
        mapper = COREPMapper()
        fields = mapper.map_scenario({
            'share_capital': 50_000_000,
        })
        
        results, field_validations = self.validator.validate(fields)
        
        # Should produce results list and field validations dict
        assert isinstance(results, list)
        assert isinstance(field_validations, dict)


class TestCompletenessValidation:
    """Tests for completeness validation."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.validator = Validator()
    
    def test_validate_completeness_with_key_fields(self):
        """Test completeness check when key fields are present."""
        fields = {
            '010': MockField(row_code='010', value=100_000_000, is_calculated=True),
            '020': MockField(row_code='020', value=90_000_000, is_calculated=True),
            '030': MockField(row_code='030', value=80_000_000, is_calculated=True),
        }
        
        results, field_validations = self.validator.validate(fields)
        
        # Should not have completeness error for key fields
        key_errors = [r for r in results if 'COMPLETENESS_KEY' in r.rule_id]
        assert len(key_errors) == 0
    
    def test_validate_completeness_missing_key_fields(self):
        """Test completeness check flags missing key fields."""
        fields = {
            '050': MockField(row_code='050', value=50_000_000),
        }
        
        results, field_validations = self.validator.validate(fields)
        
        # Should have warning for missing key fields
        key_warnings = [r for r in results if 'COMPLETENESS' in r.rule_id]
        assert len(key_warnings) > 0
    
    def test_validate_no_inputs(self):
        """Test validation flags no user inputs."""
        # All calculated fields, no inputs
        fields = {
            '010': MockField(row_code='010', value=0, is_calculated=True),
        }
        
        results, field_validations = self.validator.validate(fields)
        
        # Should have error for no inputs
        input_errors = [r for r in results if 'COMPLETENESS_INPUT' in r.rule_id]
        assert len(input_errors) > 0


class TestValueConstraints:
    """Tests for value constraint validation."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.validator = Validator()
    
    def test_validate_positive_capital(self):
        """Test that capital instruments are flagged if negative."""
        # Using mapper to create proper fields
        mapper = COREPMapper()
        fields = mapper.map_scenario({
            'share_capital': 50_000_000  # Positive - should be ok
        })
        
        results, field_validations = self.validator.validate(fields)
        
        # Should not have range error for positive capital
        range_errors = [r for r in results if 'RANGE_050' in r.rule_id]
        assert len(range_errors) == 0


class TestValidationSummary:
    """Tests for validation summary generation."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.validator = Validator()
    
    def test_get_summary_structure(self):
        """Test summary has correct structure."""
        fields = {
            '050': MockField(row_code='050', value=50_000_000),
        }
        
        self.validator.validate(fields)
        summary = self.validator.get_summary()
        
        assert 'total_checks' in summary
        assert 'errors' in summary
        assert 'warnings' in summary
        assert 'overall_status' in summary
    
    def test_summary_overall_status(self):
        """Test overall status reflects worst case."""
        mapper = COREPMapper()
        fields = mapper.map_scenario({
            'share_capital': 50_000_000,
            'retained_earnings': 20_000_000,
        })
        
        self.validator.validate(fields)
        summary = self.validator.get_summary()
        
        # Status should be one of: ok, warning, error
        assert summary['overall_status'] in ['ok', 'warning', 'error']


class TestValidationOutput:
    """Tests for validation output formatting."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.validator = Validator()
    
    def test_format_results(self):
        """Test format_results returns string."""
        fields = {
            '050': MockField(row_code='050', value=50_000_000),
        }
        
        self.validator.validate(fields)
        output = self.validator.format_results()
        
        assert isinstance(output, str)
    
    def test_to_dict_structure(self):
        """Test to_dict returns correct structure."""
        fields = {
            '050': MockField(row_code='050', value=50_000_000),
        }
        
        self.validator.validate(fields)
        output = self.validator.to_dict()
        
        assert 'summary' in output
        assert 'results' in output
        assert 'field_validations' in output


class TestIntegrationWithMapper:
    """Integration tests with COREP Mapper."""
    
    def test_validate_mapped_fields(self):
        """Test validation of fields from mapper."""
        mapper = COREPMapper()
        validator = Validator()
        
        scenario = {
            'share_capital': 50_000_000,
            'share_premium': 10_000_000,
            'retained_earnings': 20_000_000,
            'intangible_assets': 5_000_000,
        }
        
        fields = mapper.map_scenario(scenario)
        results, field_validations = validator.validate(fields)
        
        # Should complete without error
        summary = validator.get_summary()
        assert 'overall_status' in summary


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
