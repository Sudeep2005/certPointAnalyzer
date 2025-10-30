"""Database management for certification records using SQLite."""

import sqlite3
import aiosqlite
import json
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path

class CertificationDatabase:
    """SQLite database for storing certification records and history."""
    
    def __init__(self, db_path: str = "certifications.db"):
        self.db_path = Path(db_path)
        self.init_database()
    
    def init_database(self):
        """Initialize the database with required tables."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Create certifications table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS certifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT UNIQUE NOT NULL,
                    cert_name TEXT,
                    issuer TEXT,
                    expiration_date TEXT,
                    is_expired BOOLEAN,
                    points INTEGER,
                    reasoning TEXT,
                    scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    raw_data TEXT
                )
            """)
            
            # Create queries table for tracking user queries
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS queries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query_text TEXT NOT NULL,
                    query_type TEXT,
                    response TEXT,
                    points_awarded INTEGER,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            conn.commit()
    
    async def store_certification(self, cert_data: Dict[str, Any]) -> int:
        """Store or update certification data."""
        async with aiosqlite.connect(self.db_path) as conn:
            cursor = await conn.cursor()
            
            # Check if URL already exists
            await cursor.execute("SELECT id FROM certifications WHERE url = ?", (cert_data.get('url'),))
            existing = await cursor.fetchone()
            
            if existing:
                # Update existing record
                await cursor.execute("""
                    UPDATE certifications 
                    SET cert_name = ?, issuer = ?, expiration_date = ?, is_expired = ?,
                        points = ?, reasoning = ?, updated_at = CURRENT_TIMESTAMP, raw_data = ?
                    WHERE url = ?
                """, (
                    cert_data.get('cert_name'),
                    cert_data.get('issuer'),
                    cert_data.get('expiration_date'),
                    cert_data.get('is_expired'),
                    cert_data.get('points'),
                    cert_data.get('reasoning'),
                    json.dumps(cert_data),
                    cert_data.get('url')
                ))
                cert_id = existing[0]
            else:
                # Insert new record
                await cursor.execute("""
                    INSERT INTO certifications 
                    (url, cert_name, issuer, expiration_date, is_expired, points, reasoning, raw_data)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    cert_data.get('url'),
                    cert_data.get('cert_name'),
                    cert_data.get('issuer'),
                    cert_data.get('expiration_date'),
                    cert_data.get('is_expired'),
                    cert_data.get('points'),
                    cert_data.get('reasoning'),
                    json.dumps(cert_data)
                ))
                cert_id = cursor.lastrowid
            
            await conn.commit()
            return cert_id
    
    async def get_certification(self, url: str) -> Optional[Dict[str, Any]]:
        """Retrieve certification data by URL."""
        async with aiosqlite.connect(self.db_path) as conn:
            cursor = await conn.cursor()
            await cursor.execute("""
                SELECT * FROM certifications WHERE url = ?
            """, (url,))
            
            row = await cursor.fetchone()
            if row:
                columns = [description[0] for description in cursor.description]
                return dict(zip(columns, row))
            return None
    
    async def log_query(self, query_text: str, query_type: str, response: str, points_awarded: int = 0):
        """Log user queries and responses."""
        async with aiosqlite.connect(self.db_path) as conn:
            cursor = await conn.cursor()
            await cursor.execute("""
                INSERT INTO queries (query_text, query_type, response, points_awarded)
                VALUES (?, ?, ?, ?)
            """, (query_text, query_type, response, points_awarded))
            await conn.commit()
    
    async def get_recent_queries(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent queries for analysis."""
        async with aiosqlite.connect(self.db_path) as conn:
            cursor = await conn.cursor()
            await cursor.execute("""
                SELECT * FROM queries ORDER BY timestamp DESC LIMIT ?
            """, (limit,))
            
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in rows]
    
    async def get_certification_stats(self) -> Dict[str, Any]:
        """Get statistics about stored certifications."""
        async with aiosqlite.connect(self.db_path) as conn:
            cursor = await conn.cursor()
            
            # Total certifications
            await cursor.execute("SELECT COUNT(*) FROM certifications")
            total_certs = (await cursor.fetchone())[0]
            
            # Expired vs active
            await cursor.execute("SELECT COUNT(*) FROM certifications WHERE is_expired = 1")
            expired_certs = (await cursor.fetchone())[0]
            
            # Points distribution
            await cursor.execute("""
                SELECT points, COUNT(*) as count 
                FROM certifications 
                WHERE points IS NOT NULL 
                GROUP BY points
            """)
            points_dist = await cursor.fetchall()
            
            # Top issuers
            await cursor.execute("""
                SELECT issuer, COUNT(*) as count 
                FROM certifications 
                WHERE issuer IS NOT NULL 
                GROUP BY issuer 
                ORDER BY count DESC 
                LIMIT 5
            """)
            top_issuers = await cursor.fetchall()
            
            return {
                "total_certifications": total_certs,
                "expired_certifications": expired_certs,
                "active_certifications": total_certs - expired_certs,
                "points_distribution": dict(points_dist),
                "top_issuers": dict(top_issuers)
            }

# Global database instance
db = CertificationDatabase()