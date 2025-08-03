"""
BigQuery Connector

Provides connectivity and operations for Google BigQuery with multi-tenant support.
"""
from typing import Any, Dict, List, Optional, Union
from google.cloud import bigquery
from google.oauth2 import service_account
from ..models import Alert, MetricDataPoint
from . import DatabaseConnection, DatabaseType
import logging
import json
import pandas as pd

logger = logging.getLogger(__name__)

class BigQueryConnector(DatabaseConnection):
    """BigQuery connector with multi-tenant support."""
    
    def __init__(self, config: Dict[str, Any], tenant_id: Optional[str] = None):
        """
        Initialize BigQuery connection.
        
        Args:
            config: BigQuery configuration
            tenant_id: Optional tenant identifier
        """
        super().__init__(config, tenant_id)
        self.project_id = config.get('project_id')
        self.dataset_id = config.get('dataset_id')
        self.credentials = None
        self.client = None
        
        # Initialize credentials if service account info is provided
        if 'service_account_info' in config:
            self.credentials = service_account.Credentials.from_service_account_info(
                config['service_account_info']
            )
    
    async def connect(self) -> None:
        """Establish connection to BigQuery."""
        try:
            self.client = bigquery.Client(
                project=self.project_id,
                credentials=self.credentials
            )
            logger.info(f"Connected to BigQuery project: {self.project_id}")
        except Exception as e:
            logger.error(f"Failed to connect to BigQuery: {e}")
            raise
    
    async def disconnect(self) -> None:
        """Close the BigQuery client."""
        if self.client:
            self.client.close()
            logger.info("BigQuery client closed")
    
    def _apply_tenant_filter(self, query: str, tenant_column: str = 'tenant_id') -> str:
        """
        Apply tenant filter to BigQuery SQL query.
        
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
            return f"{query} WHERE {tenant_column} = @tenant_id"
        else:
            return f"{query} AND {tenant_column} = @tenant_id"
    
    async def execute_query(
        self, 
        query: str, 
        params: Optional[Dict] = None,
        use_legacy_sql: bool = False
    ) -> List[Dict]:
        """
        Execute a BigQuery SQL query and return results.
        
        Args:
            query: SQL query string
            params: Dictionary of query parameters
            use_legacy_sql: Whether to use legacy SQL syntax
            
        Returns:
            List of result rows as dictionaries
        """
        if not self.client:
            await self.connect()
        
        # Add tenant filter if tenant_id is set
        if self.tenant_id:
            query = self._apply_tenant_filter(query)
            params = params or {}
            params['tenant_id'] = self.tenant_id
        
        try:
            # Convert params to BigQuery Parameter objects
            job_config = bigquery.QueryJobConfig()
            job_config.use_legacy_sql = use_legacy_sql
            
            if params:
                query_params = []
                for name, value in params.items():
                    if isinstance(value, str):
                        param_type = 'STRING'
                    elif isinstance(value, (int, float)):
                        param_type = 'INT64' if isinstance(value, int) else 'FLOAT64'
                    elif isinstance(value, bool):
                        param_type = 'BOOL'
                    else:
                        param_type = 'STRING'
                        value = str(value)
                    
                    query_params.append(
                        bigquery.ScalarQueryParameter(name, param_type, value)
                    )
                
                job_config.query_parameters = query_params
            
            # Execute the query
            query_job = self.client.query(query, job_config=job_config)
            
            # Convert to list of dicts
            results = []
            for row in query_job:
                results.append(dict(row))
                
            return results
            
        except Exception as e:
            logger.error(f"Error executing BigQuery query: {e}")
            raise
    
    async def get_metrics(self, metric_queries: List[Dict]) -> Dict[str, Any]:
        """
        Get BigQuery metrics.
        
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
                # Execute the query
                rows = await self.execute_query(query, params)
                
                # If single row with single value, return just the value
                if len(rows) == 1 and len(rows[0]) == 1:
                    results[metric_name] = next(iter(rows[0].values()))
                else:
                    results[metric_name] = rows
                    
            except Exception as e:
                logger.error(f"Error getting metric '{metric_name}': {e}")
                results[metric_name] = {"error": str(e)}
        
        return results
    
    async def get_table_metrics(self, dataset_id: str = None, table_id: str = None) -> Dict[str, Any]:
        """
        Get metrics for BigQuery tables.
        
        Args:
            dataset_id: Optional dataset ID to filter by
            table_id: Optional table ID to filter by
            
        Returns:
            Dictionary containing table metrics
        """
        if not dataset_id and not self.dataset_id:
            raise ValueError("Dataset ID must be provided in config or as parameter")
            
        dataset_id = dataset_id or self.dataset_id
        
        try:
            # Get dataset reference
            dataset_ref = self.client.dataset(dataset_id)
            tables = list(self.client.list_tables(dataset_ref))
            
            metrics = {}
            for table in tables:
                if table_id and table.table_id != table_id:
                    continue
                    
                # Get table details
                table_ref = dataset_ref.table(table.table_id)
                table_obj = self.client.get_table(table_ref)
                
                # Get row count
                query = f"""
                    SELECT COUNT(*) as row_count 
                    FROM `{table_obj.project}.{table_obj.dataset_id}.{table_obj.table_id}`
                """
                
                if self.tenant_id:
                    query += f" WHERE tenant_id = @tenant_id"
                
                row_count = await self.execute_query(query)
                
                # Get size info
                size_mb = table_obj.num_bytes / (1024 * 1024)  # Convert to MB
                
                metrics[table.table_id] = {
                    "row_count": row_count[0]['row_count'] if row_count else 0,
                    "size_mb": size_mb,
                    "created": table_obj.created.isoformat(),
                    "modified": table_obj.modified.isoformat(),
                    "schema": [dict(field) for field in table_obj.schema]
                }
            
            return metrics
            
        except Exception as e:
            logger.error(f"Error getting table metrics: {e}")
            raise

# Register the connector with the factory
from . import DatabaseFactory  # noqa
DatabaseFactory.register_connector(DatabaseType.BIGQUERY, BigQueryConnector)
