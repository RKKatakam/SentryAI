"""
Database Configuration Manager

Manages database connections and configurations with multi-tenant support.
"""
import os
import json
from typing import Dict, Any, Optional, List
from pathlib import Path
import yaml
from . import DatabaseFactory, DatabaseType
import logging

logger = logging.getLogger(__name__)

class DBConfigManager:
    """Manages database configurations and connections with multi-tenant support."""
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize the configuration manager.
        
        Args:
            config_path: Path to the configuration file or directory
        """
        self.config_path = config_path or os.getenv('DB_CONFIG_PATH', 'config/databases')
        self.configs: Dict[str, Dict[str, Any]] = {}
        self.connections: Dict[str, Any] = {}
        self.tenants: Dict[str, Dict[str, Any]] = {}
        
        # Load configurations on initialization
        self.load_configs()
    
    def load_configs(self) -> None:
        """Load database configurations from the config path."""
        try:
            config_path = Path(self.config_path)
            
            # If it's a file, load it directly
            if config_path.is_file():
                self._load_config_file(config_path)
            # If it's a directory, load all .yaml and .json files
            elif config_path.is_dir():
                for ext in ('*.yaml', '*.yml', '*.json'):
                    for config_file in config_path.glob(ext):
                        self._load_config_file(config_file)
            
            logger.info(f"Loaded {len(self.configs)} database configurations")
            
        except Exception as e:
            logger.error(f"Error loading database configurations: {e}")
            raise
    
    def _load_config_file(self, config_file: Path) -> None:
        """Load a single configuration file."""
        try:
            with open(config_file, 'r') as f:
                if config_file.suffix.lower() in ('.yaml', '.yml'):
                    config_data = yaml.safe_load(f)
                else:  # .json
                    config_data = json.load(f)
                
                # Handle different config file formats
                if isinstance(config_data, list):
                    for cfg in config_data:
                        self._process_config(cfg)
                elif isinstance(config_data, dict):
                    # Check if it's a tenant config
                    if 'tenants' in config_data and 'databases' in config_data:
                        self._process_tenant_config(config_data)
                    else:
                        self._process_config(config_data)
                
                logger.debug(f"Loaded config from {config_file}")
                
        except Exception as e:
            logger.error(f"Error loading config file {config_file}: {e}")
            raise
    
    def _process_config(self, config: Dict[str, Any]) -> None:
        """Process a single database configuration."""
        if not all(k in config for k in ['id', 'type']):
            logger.warning("Skipping invalid config (missing required fields)")
            return
            
        config_id = config['id']
        self.configs[config_id] = config
        
        # If this is a tenant config, store it separately
        if config.get('is_tenant_specific', False):
            tenant_id = config.get('tenant_id')
            if tenant_id:
                if tenant_id not in self.tenants:
                    self.tenants[tenant_id] = {'databases': {}}
                self.tenants[tenant_id]['databases'][config_id] = config
    
    def _process_tenant_config(self, config: Dict[str, Any]) -> None:
        """Process a tenant configuration with multiple databases."""
        tenant_id = config.get('id')
        if not tenant_id:
            logger.warning("Skipping tenant config with no ID")
            return
            
        # Store tenant metadata
        self.tenants[tenant_id] = {
            'name': config.get('name', tenant_id),
            'description': config.get('description', ''),
            'metadata': config.get('metadata', {}),
            'databases': {}
        }
        
        # Process each database in the tenant
        for db_config in config.get('databases', []):
            if not all(k in db_config for k in ['id', 'type']):
                logger.warning("Skipping invalid database config in tenant")
                continue
                
            # Add tenant ID to the config
            db_config['tenant_id'] = tenant_id
            db_id = f"{tenant_id}_{db_config['id']}"
            
            self.configs[db_id] = db_config
            self.tenants[tenant_id]['databases'][db_id] = db_config
    
    def get_connection_config(
        self, 
        db_id: str, 
        tenant_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get a database connection configuration.
        
        Args:
            db_id: Database configuration ID
            tenant_id: Optional tenant ID for tenant-specific configs
            
        Returns:
            Database configuration dictionary
        """
        # Try to get tenant-specific config first
        if tenant_id and tenant_id in self.tenants:
            tenant_dbs = self.tenants[tenant_id].get('databases', {})
            if db_id in tenant_dbs:
                return tenant_dbs[db_id]
            
            # Try with tenant_id prefix
            tenant_db_id = f"{tenant_id}_{db_id}"
            if tenant_db_id in tenant_dbs:
                return tenant_dbs[tenant_db_id]
        
        # Fall back to global config
        if db_id in self.configs:
            return self.configs[db_id]
            
        raise ValueError(f"Database configuration '{db_id}' not found")
    
    def get_connection(
        self, 
        db_id: str, 
        tenant_id: Optional[str] = None,
        force_new: bool = False
    ) -> Any:
        """
        Get a database connection.
        
        Args:
            db_id: Database configuration ID
            tenant_id: Optional tenant ID for tenant-specific connections
            force_new: If True, create a new connection even if one exists
            
        Returns:
            Database connection object
        """
        connection_key = f"{tenant_id}_{db_id}" if tenant_id else db_id
        
        # Return existing connection if it exists and we're not forcing a new one
        if not force_new and connection_key in self.connections:
            return self.connections[connection_key]
        
        # Get the config
        config = self.get_connection_config(db_id, tenant_id)
        
        # Create a new connection
        try:
            db_type = DatabaseType(config['type'].lower())
            connection = DatabaseFactory.create_connection(
                db_type=db_type,
                config=config,
                tenant_id=tenant_id
            )
            
            # Store the connection
            self.connections[connection_key] = connection
            return connection
            
        except Exception as e:
            logger.error(f"Error creating database connection {db_id}: {e}")
            raise
    
    async def close_all_connections(self) -> None:
        """Close all database connections."""
        for conn_key, conn in list(self.connections.items()):
            try:
                if hasattr(conn, 'disconnect'):
                    await conn.disconnect()
                del self.connections[conn_key]
            except Exception as e:
                logger.error(f"Error closing connection {conn_key}: {e}")
    
    def get_tenant_databases(self, tenant_id: str) -> Dict[str, Dict]:
        """
        Get all database configurations for a tenant.
        
        Args:
            tenant_id: Tenant ID
            
        Returns:
            Dictionary of database configurations
        """
        return self.tenants.get(tenant_id, {}).get('databases', {})
    
    def list_tenants(self) -> List[Dict[str, Any]]:
        """
        Get a list of all tenants and their databases.
        
        Returns:
            List of tenant dictionaries with their database configurations
        """
        result = []
        for tenant_id, tenant_data in self.tenants.items():
            tenant_info = {
                'id': tenant_id,
                'name': tenant_data.get('name', tenant_id),
                'description': tenant_data.get('description', ''),
                'database_count': len(tenant_data.get('databases', {})),
                'databases': list(tenant_data.get('databases', {}).keys())
            }
            result.append(tenant_info)
        return result

# Global instance
config_manager = DBConfigManager()

def get_db_manager() -> DBConfigManager:
    """Get the global database configuration manager instance."""
    return config_manager
