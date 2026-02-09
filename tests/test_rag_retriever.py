"""
Unit tests for RAG Retriever module.
Tests regulatory text retrieval and keyword matching.
"""

import pytest
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from lib.rag_retriever import RAGRetriever, RegulatoryReference


class TestRetrieverInitialization:
    """Tests for RAGRetriever initialization."""
    
    def test_init_loads_knowledge_base(self):
        """Test that retriever loads knowledge base on init."""
        retriever = RAGRetriever()
        assert retriever.knowledge_base is not None
        assert 'articles' in retriever.knowledge_base
    
    def test_init_with_invalid_path(self):
        """Test initialization with invalid path raises error."""
        with pytest.raises(FileNotFoundError):
            RAGRetriever(kb_path="invalid/path.json")


class TestKeywordRetrieval:
    """Tests for keyword-based retrieval."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.retriever = RAGRetriever()
    
    def test_retrieve_cet1_keywords(self):
        """Test retrieval for CET1-related keywords."""
        results = self.retriever.retrieve("CET1 capital instruments")
        
        assert len(results) > 0
        # Should find CET1-related articles
        assert any('CET1' in ref.title or 'Common Equity' in ref.title for ref in results)
    
    def test_retrieve_tier1_keywords(self):
        """Test retrieval for Tier 1 keywords."""
        results = self.retriever.retrieve("Tier 1 capital")
        
        assert len(results) > 0
    
    def test_retrieve_deductions_keywords(self):
        """Test retrieval for deduction-related keywords."""
        results = self.retriever.retrieve("intangible assets goodwill deductions")
        
        assert len(results) > 0
        # Should find deduction articles
        assert any('36' in ref.reference or 'deduction' in ref.title.lower() for ref in results)
    
    def test_retrieve_own_funds_keywords(self):
        """Test retrieval for own funds keywords."""
        results = self.retriever.retrieve("own funds total capital")
        
        assert len(results) > 0
    
    def test_retrieve_returns_sorted_by_relevance(self):
        """Test that results are sorted by relevance."""
        results = self.retriever.retrieve("CET1 capital instruments share premium")
        
        if len(results) > 1:
            for i in range(len(results) - 1):
                assert results[i].relevance_score >= results[i + 1].relevance_score
    
    def test_retrieve_respects_top_k(self):
        """Test that top_k limit is respected."""
        results = self.retriever.retrieve("capital", top_k=3)
        
        assert len(results) <= 3
    
    def test_retrieve_respects_min_relevance(self):
        """Test that min_relevance filter is applied."""
        results = self.retriever.retrieve("capital", min_relevance=0.5)
        
        for ref in results:
            assert ref.relevance_score >= 0.5
    
    def test_retrieve_empty_query(self):
        """Test retrieval with empty query."""
        results = self.retriever.retrieve("")
        
        assert results == []
    
    def test_retrieve_no_match(self):
        """Test retrieval with unrelated query."""
        results = self.retriever.retrieve("xyz123 nonexistent term")
        
        # Should return empty or very low relevance results
        assert len(results) == 0 or all(r.relevance_score < 0.1 for r in results)


class TestRowBasedRetrieval:
    """Tests for COREP row-based retrieval."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.retriever = RAGRetriever()
    
    def test_retrieve_for_row_030(self):
        """Test retrieval for CET1 row (030)."""
        results = self.retriever.retrieve_for_row('030')
        
        assert len(results) > 0
        # All results should include row 030
        for ref in results:
            assert '030' in ref.corep_rows
    
    def test_retrieve_for_row_010(self):
        """Test retrieval for Own Funds row (010)."""
        results = self.retriever.retrieve_for_row('010')
        
        assert len(results) > 0
        for ref in results:
            assert '010' in ref.corep_rows
    
    def test_retrieve_for_row_200(self):
        """Test retrieval for intangibles row (200)."""
        results = self.retriever.retrieve_for_row('200')
        
        # May or may not have results depending on KB
        if len(results) > 0:
            for ref in results:
                assert '200' in ref.corep_rows
    
    def test_retrieve_for_nonexistent_row(self):
        """Test retrieval for row that doesn't exist in KB."""
        results = self.retriever.retrieve_for_row('999')
        
        assert results == []


class TestFormulaRetrieval:
    """Tests for formula retrieval."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.retriever = RAGRetriever()
    
    def test_get_formula_own_funds(self):
        """Test getting own funds formula."""
        formula = self.retriever.get_formula('own_funds')
        
        if formula:  # May not exist in all KB versions
            assert 'formula' in formula
            assert 'reference' in formula
    
    def test_get_formula_cet1(self):
        """Test getting CET1 formula."""
        formula = self.retriever.get_formula('cet1_capital')
        
        if formula:
            assert 'formula' in formula
    
    def test_get_formula_nonexistent(self):
        """Test getting nonexistent formula."""
        formula = self.retriever.get_formula('nonexistent_formula')
        
        assert formula is None
    
    def test_get_all_formulas(self):
        """Test getting all formulas."""
        formulas = self.retriever.get_all_formulas()
        
        assert isinstance(formulas, dict)


class TestOutputFormatting:
    """Tests for output formatting."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.retriever = RAGRetriever()
    
    def test_format_references(self):
        """Test formatting references for display."""
        results = self.retriever.retrieve("CET1 capital")
        formatted = self.retriever.format_references(results)
        
        assert isinstance(formatted, str)
        if results:
            assert len(formatted) > 0
    
    def test_format_empty_references(self):
        """Test formatting empty references."""
        formatted = self.retriever.format_references([])
        
        assert "No relevant" in formatted
    
    def test_to_dict(self):
        """Test converting references to dict format."""
        results = self.retriever.retrieve("CET1 capital")
        dict_results = self.retriever.to_dict(results)
        
        assert isinstance(dict_results, list)
        if results:
            assert len(dict_results) == len(results)
            assert 'article_id' in dict_results[0]
            assert 'reference' in dict_results[0]
            assert 'relevance_score' in dict_results[0]


class TestRegulatoryReference:
    """Tests for RegulatoryReference dataclass."""
    
    def test_reference_creation(self):
        """Test creating a RegulatoryReference."""
        ref = RegulatoryReference(
            article_id='CRR_Art_26',
            reference='CRR Article 26',
            title='CET1 Items',
            text='CET1 items consist of...',
            keywords=['CET1', 'capital'],
            corep_rows=['030'],
            relevance_score=0.85
        )
        
        assert ref.article_id == 'CRR_Art_26'
        assert ref.relevance_score == 0.85
        assert '030' in ref.corep_rows
    
    def test_reference_default_relevance(self):
        """Test default relevance score."""
        ref = RegulatoryReference(
            article_id='test',
            reference='test',
            title='test',
            text='test',
            keywords=[],
            corep_rows=[]
        )
        
        assert ref.relevance_score == 0.0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
