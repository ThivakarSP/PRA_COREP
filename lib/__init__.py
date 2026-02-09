# PRA COREP Library Package
"""
Core modules for COREP regulatory reporting:
- corep_mapper: Maps scenario data to COREP template fields
- rag_retriever: Retrieves relevant regulatory text
- validator: Validates data against COREP rules
- audit_logger: Generates audit trail for compliance
"""

from .corep_mapper import COREPMapper
from .rag_retriever import RAGRetriever
from .validator import Validator
from .audit_logger import AuditLogger

__all__ = ['COREPMapper', 'RAGRetriever', 'Validator', 'AuditLogger']
