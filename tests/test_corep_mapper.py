"""
Unit tests for COREP Mapper module.
Tests scenario parsing and field mapping functionality.
"""

import pytest
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from lib.corep_mapper import COREPMapper, COREPField, parse_and_map


class TestScenarioParsing:
    """Tests for natural language scenario parsing."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.mapper = COREPMapper()
    
    def test_parse_simple_assignment(self):
        """Test parsing simple assignment format."""
        scenario = "Share capital = £50m"
        result = self.mapper.parse_scenario(scenario)
        
        assert 'share_capital' in result
        assert result['share_capital'] == 50_000_000
    
    def test_parse_multiple_values(self):
        """Test parsing multiple values in one scenario."""
        scenario = """
        Share capital = £50m
        Retained earnings = £20m
        Goodwill = £5m
        """
        result = self.mapper.parse_scenario(scenario)
        
        assert 'share_capital' in result
        assert 'retained_earnings' in result
        assert 'intangible_assets' in result  # Goodwill maps to intangible_assets
        
        assert result['share_capital'] == 50_000_000
        assert result['retained_earnings'] == 20_000_000
        assert result['intangible_assets'] == 5_000_000
    
    def test_parse_with_different_multipliers(self):
        """Test parsing with different multipliers (m, million, bn, k)."""
        scenarios = [
            ("Share capital = 50m", 50_000_000),
            ("Share capital = 50 million", 50_000_000),
            ("Share capital = 1bn", 1_000_000_000),
            ("Share capital = 1 billion", 1_000_000_000),
            ("Share capital = 500k", 500_000),
            ("Share capital = 500 thousand", 500_000),
        ]
        
        for scenario, expected in scenarios:
            result = self.mapper.parse_scenario(scenario)
            assert result.get('share_capital') == expected, f"Failed for: {scenario}"
    
    def test_parse_with_currency_symbols(self):
        """Test parsing with different currency symbols."""
        scenarios = [
            "Share capital = £50m",
            "Share capital = $50m",
            "Share capital = €50m",
        ]
        
        for scenario in scenarios:
            result = self.mapper.parse_scenario(scenario)
            assert result.get('share_capital') == 50_000_000
    
    def test_parse_with_commas(self):
        """Test parsing values with commas."""
        scenario = "Share capital = 50,000,000"
        result = self.mapper.parse_scenario(scenario)
        
        assert result.get('share_capital') == 50_000_000
    
    def test_parse_colon_format(self):
        """Test parsing with colon separator."""
        scenario = "Share capital: £50m"
        result = self.mapper.parse_scenario(scenario)
        
        assert result.get('share_capital') == 50_000_000
    
    def test_parse_empty_scenario(self):
        """Test parsing empty scenario."""
        result = self.mapper.parse_scenario("")
        assert result == {}
    
    def test_parse_unrecognized_fields(self):
        """Test that unrecognized fields are ignored."""
        scenario = "Random field = £100m"
        result = self.mapper.parse_scenario(scenario)
        
        assert len(result) == 0


class TestFieldMapping:
    """Tests for COREP field mapping."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.mapper = COREPMapper()
    
    def test_map_simple_input(self):
        """Test mapping a simple input."""
        scenario = {'share_capital': 50_000_000}
        fields = self.mapper.map_scenario(scenario)
        
        assert '050' in fields  # Paid up capital row
        assert fields['050'].value == 50_000_000
        assert fields['050'].is_calculated == False
    
    def test_map_calculates_cet1(self):
        """Test that CET1 is calculated from components."""
        scenario = {
            'share_capital': 50_000_000,
            'share_premium': 10_000_000,
            'retained_earnings': 20_000_000,
        }
        fields = self.mapper.map_scenario(scenario)
        
        # CET1 should be calculated
        assert '030' in fields
        assert fields['030'].is_calculated == True
        assert fields['030'].value == 80_000_000  # 50 + 10 + 20
    
    def test_map_with_deductions(self):
        """Test mapping with deductions."""
        scenario = {
            'share_capital': 50_000_000,
            'retained_earnings': 20_000_000,
            'intangible_assets': 5_000_000,
        }
        fields = self.mapper.map_scenario(scenario)
        
        # Deduction should be negative
        assert '200' in fields  # Intangibles row
        assert fields['200'].value == -5_000_000
        assert fields['200'].is_negative == True
    
    def test_map_calculates_own_funds(self):
        """Test that Own Funds is calculated from all tiers."""
        scenario = {
            'share_capital': 50_000_000,
            'retained_earnings': 20_000_000,
            'at1_instruments': 10_000_000,
            't2_instruments': 5_000_000,
        }
        fields = self.mapper.map_scenario(scenario)
        
        # Own Funds should aggregate all tiers
        assert '010' in fields
        assert fields['010'].is_calculated == True
    
    def test_map_empty_scenario(self):
        """Test mapping empty scenario."""
        fields = self.mapper.map_scenario({})
        
        # Should still have calculated totals (at 0)
        assert len(fields) > 0


class TestTemplateOutput:
    """Tests for template output generation."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.mapper = COREPMapper()
    
    def test_get_template_output_structure(self):
        """Test template output has correct structure."""
        self.mapper.map_scenario({'share_capital': 50_000_000})
        output = self.mapper.get_template_output()
        
        assert 'template_id' in output
        assert 'template_name' in output
        assert 'fields' in output
        assert 'raw_inputs' in output
    
    def test_get_summary(self):
        """Test summary output."""
        scenario = {
            'share_capital': 50_000_000,
            'retained_earnings': 20_000_000,
        }
        self.mapper.map_scenario(scenario)
        summary = self.mapper.get_summary()
        
        assert 'own_funds' in summary
        assert 'cet1_capital' in summary
        assert 'populated_fields' in summary
        assert summary['populated_fields'] > 0


class TestConvenienceFunction:
    """Tests for parse_and_map convenience function."""
    
    def test_parse_and_map_basic(self):
        """Test parse_and_map convenience function."""
        scenario_text = "Share capital = £50m, Retained earnings = £20m"
        fields, summary = parse_and_map(scenario_text)
        
        assert len(fields) > 0
        assert summary['populated_fields'] > 0
    
    def test_parse_and_map_returns_summary(self):
        """Test that parse_and_map returns proper summary."""
        scenario_text = "Share capital = £50m"
        fields, summary = parse_and_map(scenario_text)
        
        assert 'cet1_capital' in summary
        assert 'calculated_fields' in summary
        assert 'input_fields' in summary


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
