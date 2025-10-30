"""Configuration management for the certification credit point system."""

import json
import os
from pathlib import Path
from typing import Dict, Any

class Config:
    """Configuration class for managing cert point mappings and settings."""
    
    def __init__(self):
        self.config_dir = Path(__file__).parent.parent / "config"
        self.cert_mapping_file = self.config_dir / "cert_point_mapping.json"
        self._cert_config = None
    
    @property
    def cert_config(self) -> Dict[str, Any]:
        """Load and return certification configuration."""
        if self._cert_config is None:
            with open(self.cert_mapping_file, 'r') as f:
                self._cert_config = json.load(f)
        return self._cert_config
    
    def get_point_rules(self) -> Dict[str, Any]:
        """Get point rules from configuration."""
        return self.cert_config["point_rules"]
    
    def get_cert_mappings(self) -> Dict[str, Any]:
        """Get specific certification mappings."""
        return self.cert_config["cert_mappings"]
    
    def calculate_points(self, cert_name: str, issuer: str = "") -> tuple[int, str]:
        """
        Calculate points for a certification based on name and issuer.
        
        Args:
            cert_name: Name of the certification
            issuer: Issuer/provider of the certification
            
        Returns:
            Tuple of (points, reasoning)
        """
        cert_name_lower = cert_name.lower()
        issuer_lower = issuer.lower()
        
        # Check specific mappings first
        cert_mappings = self.get_cert_mappings()
        for provider, certs in cert_mappings.items():
            if provider in issuer_lower or provider in cert_name_lower:
                for cert_key, points in certs.items():
                    if cert_key in cert_name_lower:
                        category = "professional" if points == 10 else "associate" if points == 5 else "default"
                        return points, f"Found specific mapping for {provider.upper()} {cert_key} - {category} level"
        
        # Check keyword-based rules
        point_rules = self.get_point_rules()
        
        # Check professional keywords
        for keyword in point_rules["professional"]["keywords"]:
            if keyword in cert_name_lower:
                return point_rules["professional"]["points"], f"Matched professional keyword: '{keyword}'"
        
        # Check associate/hashicorp keywords
        for keyword in point_rules["associate"]["keywords"]:
            if keyword in cert_name_lower or keyword in issuer_lower:
                return point_rules["associate"]["points"], f"Matched associate/hashicorp keyword: '{keyword}'"
        
        # Default points
        return point_rules["default"]["points"], "No specific keywords matched - default points"

# Global config instance
config = Config()