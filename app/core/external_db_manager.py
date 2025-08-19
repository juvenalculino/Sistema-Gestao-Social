# -*- coding: utf-8 -*-

"""
Módulo Gerenciador de Banco de Dados Externo

Este módulo contém a lógica para se conectar e realizar buscas em arquivos
de banco de dados SQLite externos, como 'beneficiarios.db' ou 'data.db'.
"""

import sqlite3
import logging
from unidecode import unidecode

class ExternalDBManager:
    """
    Gerencia a conexão e as operações em um banco de dados SQLite externo.
    """
    def __init__(self, db_path):
        """
        Construtor da classe.
        :param db_path: O caminho para o arquivo de banco de dados (.db).
        """
        self.db_path = db_path
        self.connection = None

    def get_connection(self):
        """Retorna uma conexão SQLite usando um gerenciador de contexto."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                logging.info(f"Conexão estabelecida com: {self.db_path}")
                return conn
        except sqlite3.Error as e:
            logging.error(f"Erro ao conectar: {e}")
            return None

    def _get_table_and_column_names(self, conn):
        """Descobre o nome da tabela principal e suas colunas."""
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
            table_name = cursor.fetchone()[0]
            cursor.execute(f'PRAGMA table_info("{table_name}");')
            columns = [info[1] for info in cursor.fetchall()]
            return table_name, columns
        except sqlite3.Error as e:
            logging.error(f"Erro ao inspecionar o schema: {e}")
            return None, None

    def search(self, search_term, columns_to_search=None):
        """Realiza uma busca flexível no banco de dados externo."""
        if columns_to_search is None:
            columns_to_search = ['cpf', 'nis', 'nome', 'endereco']

        unaccented_term = unidecode(search_term.lower())
        numeric_term = ''.join(filter(str.isdigit, search_term))
        numeric_term_like = f"%{numeric_term}%"

        with self.get_connection() as conn:
            if conn is None:
                return None

            table_name, columns = self._get_table_and_column_names(conn)
            if not table_name or not columns:
                logging.error("Nenhuma tabela ou coluna encontrada.")
                return None

            search_clauses = []
            params = []

            for col in columns:
                col_lower = col.lower()
                if col_lower in columns_to_search:
                    if 'cpf' in col_lower or 'nis' in col_lower:
                        if numeric_term:
                            search_clauses.append(f'CAST("{col}" AS TEXT) LIKE ?')
                            params.append(numeric_term_like)
                    else:
                        # Para colunas de texto, usamos unidecode no Python
                        search_clauses.append(f'LOWER("{col}") LIKE ?')
                        params.append(f"%{unaccented_term}%")

            if not search_clauses:
                logging.warning("Nenhuma coluna de busca válida encontrada.")
                return []

            where_clause = " OR ".join(search_clauses)
            query = f'SELECT * FROM "{table_name}" WHERE {where_clause}'

            try:
                cursor = conn.cursor()
                cursor.execute(query, tuple(params))
                results = [dict(row) for row in cursor.fetchall()]
                return results
            except sqlite3.Error as e:
                logging.error(f"Erro ao executar a busca: {e}")
                return None
