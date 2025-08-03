"""
Redis Connector

Provides connectivity and operations for Redis with multi-tenant support.
"""
import asyncio
from typing import Any, Dict, List, Optional, Union
import aioredis
from ..models import Alert, MetricDataPoint
from . import DatabaseConnection, DatabaseType
import logging
import json

logger = logging.getLogger(__name__)

class RedisConnector(DatabaseConnection):
    """Redis connector with multi-tenant support using key prefixes."""
    
    def __init__(self, config: Dict[str, Any], tenant_id: Optional[str] = None):
        """
        Initialize Redis connection.
        
        Args:
            config: Redis configuration
            tenant_id: Optional tenant identifier
        """
        super().__init__(config, tenant_id)
        self.key_prefix = f"tenant:{tenant_id}:" if tenant_id else ""
    
    async def connect(self) -> None:
        """Establish connection to Redis."""
        try:
            self.connection = await aioredis.create_redis_pool(
                f"redis://{self.config.get('host', 'localhost')}:{self.config.get('port', 6379)}",
                password=self.config.get('password'),
                db=self.config.get('db', 0),
                encoding='utf-8',
                decode_responses=True
            )
            logger.info("Connected to Redis")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise
    
    async def disconnect(self) -> None:
        """Close the Redis connection."""
        if self.connection:
            self.connection.close()
            await self.connection.wait_closed()
            logger.info("Redis connection closed")
    
    def _add_key_prefix(self, key: str) -> str:
        """Add tenant prefix to key if tenant_id is set."""
        return f"{self.key_prefix}{key}" if self.key_prefix else key
    
    async def execute_command(self, command: str, *args, **kwargs) -> Any:
        """Execute a Redis command."""
        if not self.connection:
            await self.connect()
        
        try:
            return await self.connection.execute_command(command, *args, **kwargs)
        except Exception as e:
            logger.error(f"Error executing Redis command '{command}': {e}")
            raise
    
    async def get_metrics(self, metric_queries: List[Dict]) -> Dict[str, Any]:
        """
        Get Redis metrics.
        
        Args:
            metric_queries: List of metric specifications
            
        Returns:
            Dictionary of metric results
        """
        results = {}
        
        for query_spec in metric_queries:
            metric_name = query_spec['name']
            command = query_spec.get('command', '').upper()
            args = query_spec.get('args', [])
            
            try:
                if command == 'INFO':
                    # Handle Redis INFO command
                    section = args[0] if args else 'all'
                    info = await self.execute_command('INFO', section)
                    results[metric_name] = self._parse_redis_info(info)
                elif command == 'DBSIZE':
                    # Get database size
                    size = await self.execute_command('DBSIZE')
                    results[metric_name] = size
                elif command == 'MEMORY':
                    # Get memory usage stats
                    memory = await self.execute_command('MEMORY', 'STATS')
                    results[metric_name] = memory
                else:
                    # Default to GET for simple key lookups
                    key = self._add_key_prefix(metric_name)
                    value = await self.execute_command('GET', key)
                    results[metric_name] = value
            except Exception as e:
                logger.error(f"Error getting metric '{metric_name}': {e}")
                results[metric_name] = {"error": str(e)}
        
        return results
    
    def _parse_redis_info(self, info_str: str) -> Dict[str, Any]:
        """Parse Redis INFO command output into a dictionary."""
        result = {}
        current_section = None
        
        for line in info_str.split('\r\n'):
            line = line.strip()
            if not line or line.startswith('#'):
                if line.startswith('#'):
                    current_section = line[1:].strip()
                    result[current_section] = {}
                continue
                
            if ':' not in line:
                continue
                
            key, value = line.split(':', 1)
            key = key.strip()
            value = value.strip()
            
            # Try to convert to appropriate type
            if value.isdigit():
                value = int(value)
            elif value.replace('.', '', 1).isdigit() and value.count('.') < 2:
                value = float(value)
            elif value.lower() in ('yes', 'true'):
                value = True
            elif value.lower() in ('no', 'false'):
                value = False
            
            if current_section:
                result[current_section][key] = value
            else:
                result[key] = value
        
        return result

# Register the connector with the factory
from . import DatabaseFactory  # noqa
DatabaseFactory.register_connector(DatabaseType.REDIS, RedisConnector)
