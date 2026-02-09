"""
RAG Retriever Module
Retrieves relevant regulatory text from knowledge base using keyword matching.
Provides regulatory context for COREP field population.
"""

import json
import os
import re
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from pathlib import Path


@dataclass
class RegulatoryReference:
    """Represents a retrieved regulatory reference."""
    article_id: str
    reference: str
    title: str
    text: str
    keywords: List[str]
    corep_rows: List[str]
    relevance_score: float = 0.0


class RAGRetriever:
    """
    Retrieves regulatory text from knowledge base.
    Uses keyword matching for retrieval (production would use vector embeddings).
    """
    
    def __init__(self, kb_path: Optional[str] = None):
        """Initialize retriever with knowledge base."""
        if kb_path is None:
            kb_path = os.path.join(
                os.path.dirname(__file__), '..', 'data', 'regulatory_kb.json'
            )
        
        self.kb_path = Path(kb_path)
        self.knowledge_base = self._load_knowledge_base()
        
    def _load_knowledge_base(self) -> Dict:
        """Load regulatory knowledge base from JSON file."""
        try:
            with open(self.kb_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            raise FileNotFoundError(f"Knowledge base not found: {self.kb_path}")
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid knowledge base JSON: {e}")
    
    def _tokenize(self, text: str) -> List[str]:
        """Simple tokenization for matching."""
        text = text.lower()
        # Remove common punctuation
        text = re.sub(r'[^\w\s]', ' ', text)
        # Split on whitespace
        tokens = text.split()
        # Remove very short words
        tokens = [t for t in tokens if len(t) > 2]
        return tokens
    
    def _calculate_relevance(self, query_tokens: List[str], article: Dict) -> float:
        """Calculate relevance score based on keyword matching."""
        article_keywords = [k.lower() for k in article.get('keywords', [])]
        article_title = self._tokenize(article.get('title', ''))
        article_text = self._tokenize(article.get('text', ''))
        
        score = 0.0
        
        for token in query_tokens:
            # Exact keyword match (highest weight)
            if token in article_keywords:
                score += 3.0
            # Title match (medium weight)
            elif token in article_title:
                score += 2.0
            # Text match (lower weight)
            elif token in article_text:
                score += 1.0
            # Partial keyword match
            elif any(token in kw for kw in article_keywords):
                score += 1.5
                
        # Normalize by query length
        if len(query_tokens) > 0:
            score = score / len(query_tokens)
            
        return score
    
    def retrieve(self, query: str, top_k: int = 5, min_relevance: float = 0.1) -> List[RegulatoryReference]:
        """
        Retrieve relevant regulatory articles for a query.
        
        Args:
            query: Natural language query or scenario text
            top_k: Maximum number of results to return
            min_relevance: Minimum relevance score to include
            
        Returns:
            List of RegulatoryReference objects sorted by relevance
        """
        query_tokens = self._tokenize(query)
        
        if not query_tokens:
            return []
        
        articles = self.knowledge_base.get('articles', {})
        results = []
        
        for article_id, article_data in articles.items():
            relevance = self._calculate_relevance(query_tokens, article_data)
            
            if relevance >= min_relevance:
                results.append(RegulatoryReference(
                    article_id=article_id,
                    reference=article_data.get('reference', ''),
                    title=article_data.get('title', ''),
                    text=article_data.get('text', ''),
                    keywords=article_data.get('keywords', []),
                    corep_rows=article_data.get('corep_rows', []),
                    relevance_score=relevance
                ))
        
        # Sort by relevance descending
        results.sort(key=lambda x: x.relevance_score, reverse=True)
        
        return results[:top_k]
    
    def retrieve_for_row(self, row_code: str) -> List[RegulatoryReference]:
        """
        Retrieve regulatory references for a specific COREP row code.
        
        Args:
            row_code: COREP row code (e.g., '030' for CET1)
            
        Returns:
            List of RegulatoryReference objects for that row
        """
        articles = self.knowledge_base.get('articles', {})
        results = []
        
        for article_id, article_data in articles.items():
            corep_rows = article_data.get('corep_rows', [])
            
            if row_code in corep_rows:
                results.append(RegulatoryReference(
                    article_id=article_id,
                    reference=article_data.get('reference', ''),
                    title=article_data.get('title', ''),
                    text=article_data.get('text', ''),
                    keywords=article_data.get('keywords', []),
                    corep_rows=corep_rows,
                    relevance_score=1.0
                ))
        
        return results
    
    def get_formula(self, formula_key: str) -> Optional[Dict]:
        """
        Get formula definition from knowledge base.
        
        Args:
            formula_key: Formula identifier (e.g., 'own_funds', 'cet1_capital')
            
        Returns:
            Formula definition dictionary or None
        """
        formulas = self.knowledge_base.get('formulas', {})
        return formulas.get(formula_key)
    
    def get_all_formulas(self) -> Dict[str, Dict]:
        """Get all formula definitions from knowledge base."""
        return self.knowledge_base.get('formulas', {})
    
    def format_references(self, references: List[RegulatoryReference]) -> str:
        """
        Format retrieved references for display.
        
        Args:
            references: List of RegulatoryReference objects
            
        Returns:
            Formatted string with all references
        """
        if not references:
            return "No relevant regulatory references found."
        
        lines = []
        for i, ref in enumerate(references, 1):
            lines.append(f"\n{i}. {ref.reference} - {ref.title}")
            lines.append(f"   {ref.text[:200]}{'...' if len(ref.text) > 200 else ''}")
            if ref.corep_rows:
                lines.append(f"   COREP rows: {', '.join(ref.corep_rows)}")
            lines.append(f"   Relevance: {ref.relevance_score:.2f}")
        
        return '\n'.join(lines)
    
    def to_dict(self, references: List[RegulatoryReference]) -> List[Dict]:
        """Convert references to dictionary format."""
        return [
            {
                'article_id': ref.article_id,
                'reference': ref.reference,
                'title': ref.title,
                'text': ref.text,
                'keywords': ref.keywords,
                'corep_rows': ref.corep_rows,
                'relevance_score': ref.relevance_score
            }
            for ref in references
        ]
