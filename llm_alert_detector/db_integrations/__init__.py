"""
Database Integration Module

This module provides integration with various database systems (MySQL, Redis, BigQuery, etc.)
with support for multi-tenancy.
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Union
from datetime import datetime
import logging
from enum import Enum

logger = logging.getLogger(__name__)

class DatabaseType(Enum):
    MYSQL = "mysql"
    POSTGRES = "postgresql"
    REDIS = "redis"
    BIGQUERY = "bigquery"
    MONGO = "mongodb"
    ELASTICSEARCH = "elasticsearch"

class DatabaseConnection(ABC):
    """Abstract base class for database connections."""
    
    def __init__(self, config: Dict[str, Any], tenant_id: Optional[str] = None):
        """
        Initialize database connection.
        
        Args:
            config: Database configuration dictionary
            tenant_id: Optional tenant identifier for multi-tenant setups
        """
        self.config = config
        self.tenant_id = tenant_id
        self.connection = None
    
    @abstractmethod
    async def connect(self) -> None:
        """Establish connection to the database."""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Close the database connection."""
        pass
    
    @abstractmethod
    async def execute_query(self, query: str, params: Optional[Dict] = None) -> List[Dict]:
        """
        Execute a query and return results.
        
        Args:
            query: SQL or other query language string
            params: Parameters for the query
            
        Returns:
            List of result rows as dictionaries
        """
        pass
    
    @abstractmethod
    async def get_metrics(self, metric_queries: List[Dict]) -> Dict[str, Any]:
        """
        Get database metrics.
        
        Args:
            metric_queries: List of metric query specifications
            
        Returns:
            Dictionary of metric results
        """
        pass
    
    def _add_tenant_filter(self, query: str, tenant_column: str = 'tenant_id') -> str:
        """
        Add tenant filter to query if tenant_id is set.
        
        Args:
            query: Original query string
            tenant_column: Name of the tenant column
            
        Returns:
            Modified query with tenant filter
        """
        if not self.tenant_id:
            return query
            
        # Simple check to avoid double-adding tenant filter
        if f"{tenant_column} = " in query.lower():
            return query
            
        # Add WHERE or AND clause based on existing query
        where_pos = query.lower().find(' where ')
        if where_pos == -1:
            return f"{query} WHERE {tenant_column} = %(tenant_id)s"
        else:
            return f"{query} AND {tenant_column} = %(tenant_id)s"

class DatabaseFactory:
    """Factory for creating database connections."""
    
    _connectors = {}
    
    @classmethod
    def register_connector(cls, db_type: DatabaseType, connector_class):
        """Register a database connector class."""
        cls._connectors[db_type] = connector_class
    
    @classmethod
    def create_connection(
        cls, 
        db_type: Union[str, DatabaseType], 
        config: Dict[str, Any], 
        tenant_id: Optional[str] = None
    ) -> DatabaseConnection:
        """
        Create a database connection.
        
        Args:
            db_type: Type of database (from DatabaseType enum or string)
            config: Database configuration
            tenant_id: Optional tenant identifier
            
        Returns:
            DatabaseConnection instance
            
        Raises:
            ValueError: If db_type is not supported
        """
        if isinstance(db_type, str):
            try:
                db_type = DatabaseType(db_type.lower())
            except ValueError as e:
                raise ValueError(f"Unsupported database type: {db_type}") from e
        
        if db_type not in cls._connectors:
            raise ValueError(f"No connector registered for database type: {db_type}")
            
        return cls._connectors[db_type](config, tenant_id)

# Import connector implementations to register them
from .mysql_connector import MySQLConnector  # noqa
from .redis_connector import RedisConnector  # noqa
from .bigquery_connector import BigQueryConnector  # noqa
