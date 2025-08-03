"""
MySQL Database Connector

Provides connectivity and operations for MySQL databases with multi-tenant support.
"""
import asyncio
from typing import Any, Dict, List, Optional
import aiomysql
from ..models import Alert, MetricDataPoint
from . import DatabaseConnection, DatabaseType
import logging

logger = logging.getLogger(__name__)

class MySQLConnector(DatabaseConnection):
    """MySQL database connector with multi-tenant support."""
    
    async def connect(self) -> None:
        """Establish connection to MySQL database."""
        try:
            self.connection = await aiomysql.connect(
                host=self.config.get('host', 'localhost'),
                port=self.config.get('port', 3306),
                user=self.config.get('username'),
                password=self.config.get('password'),
                db=self.config.get('database'),
                charset='utf8mb4',
                cursorclass=aiomysql.DictCursor,
                autocommit=True
            )
            logger.info(f"Connected to MySQL database: {self.config.get('database')}")
        except Exception as e:
            logger.error(f"Failed to connect to MySQL database: {e}")
            raise
    
    async def disconnect(self) -> None:
        """Close the database connection."""
        if self.connection:
            self.connection.close()
            await self.connection.wait_closed()
            logger.info("MySQL connection closed")
    
    async def execute_query(self, query: str, params: Optional[Dict] = None) -> List[Dict]:
        """
        Execute a SQL query and return results.
        
        Args:
            query: SQL query string
            params: Dictionary of query parameters
            
        Returns:
            List of result rows as dictionaries
        """
        if not self.connection:
            await self.connect()
            
        # Add tenant filter if tenant_id is set
        if self.tenant_id:
            query = self._add_tenant_filter(query)
            params = params or {}
            params['tenant_id'] = self.tenant_id
        
        try:
            async with self.connection.cursor() as cursor:
                await cursor.execute(query, params or ())
                result = await cursor.fetchall()
                return [dict(row) for row in result]
        except Exception as e:
            logger.error(f"Error executing MySQL query: {e}")
            raise
    
    async def get_metrics(self, metric_queries: List[Dict]) -> Dict[str, Any]:
        """
        Get database metrics based on provided queries.
        
        Args:
            metric_queries: List of metric query specifications
            
        Returns:
            Dictionary containing metric results
        """
        results = {}
        
        for query_spec in metric_queries:
            metric_name = query_spec['name']
            query = query_spec['query']
            params = query_spec.get('params', {})
            
            try:
                rows = await self.execute_query(query, params)
                results[metric_name] = rows
            except Exception as e:
                logger.error(f"Error getting metric '{metric_name}': {e}")
                results[metric_name] = {"error": str(e)}
        
        return results
    
    async def get_connection_metrics(self) -> Dict[str, Any]:
        """Get database connection metrics."""
        query = """
        SELECT 
            COUNT(*) as total_connections,
            COUNT(IF(USER = %(user)s, 1, NULL)) as user_connections,
            MAX(IF(USER = %(user)s, TIME, NULL)) as last_activity
        FROM information_schema.PROCESSLIST
        """
        
        params = {
            'user': self.config.get('username')
        }
        
        try:
            result = await self.execute_query(query, params)
            return result[0] if result else {}
        except Exception as e:
            logger.error(f"Error getting connection metrics: {e}")
            return {}

# Register the connector with the factory
from . import DatabaseFactory  # noqa
DatabaseFactory.register_connector(DatabaseType.MYSQL, MySQLConnector)
