# -*- coding: utf-8 -*-

"""
Módulo de Gerenciamento de Banco de Dados (SQLite)

Este módulo encapsula toda a interação com o banco de dados local SQLite.
Ele utiliza um pool de conexões para gerenciar as conexões de forma eficiente.
"""

import shutil
import sqlite3
import logging
import threading
import time
from datetime import datetime, date, timedelta
import os
from typing import Any, Dict, List, Optional, Tuple, Union
from contextlib import contextmanager
from PySide6.QtCore import QStandardPaths
from app.utils.config_manager import ConfigManager
from app.utils.helpers import calculate_age, remove_accents
from app.core.firebase_service import FirebaseSyncService
from app.utils.signal_manager import SignalManager
import json
# --- CORREÇÃO APLICADA AQUI ---
# Importa a função do novo arquivo de utilitários, quebrando a dependência circular.
from app.utils.path_utils import resource_path


# Início da Alteração
def _convert_date(val: bytes) -> date:
    """Converte string de data do DB para objeto date."""
    return date.fromisoformat(val.decode())

def _convert_datetime(val: bytes) -> datetime:
    """Converte string de timestamp do DB para objeto datetime, de forma flexível."""
    # Decodifica o valor de bytes para string
    dt_str = val.decode()
    # Substitui o separador 'T' (padrão ISO) por um espaço, se existir
    if 'T' in dt_str:
        dt_str = dt_str.replace('T', ' ')
    # Remove informações de fuso horário, se houver (+00:00, Z, etc.)
    if '+' in dt_str:
        dt_str = dt_str.split('+')[0]
    if '.' in dt_str:
        dt_str = dt_str.split('.')[0] # Remove milissegundos

    # Tenta fazer o parse com data e hora, se falhar, tenta só com data
    try:
        return datetime.strptime(dt_str, '%Y-%m-%d %H:%M:%S')
    except ValueError:
        return datetime.strptime(dt_str, '%Y-%m-%d')
    
def _remove_accents_for_sqlite(text: str) -> str:
    """
    Função auxiliar para ser registrada no SQLite, permitindo buscas "unaccent".
    """
    if not isinstance(text, str):
        return text
    return remove_accents(text.lower())

@contextmanager
def timeit(label: str):
    """Context manager para medir o tempo de execução de uma operação."""
    start = time.monotonic()
    try:
        yield
    finally:
        end = time.monotonic()
        logging.debug(f"{label} executado em {end - start:.4f} segundos")

class DatabaseManager:
    """
    Gerenciador de Banco de Dados Singleton.
    
    Mantém uma única conexão persistente com o banco de dados, configurada
    para ser segura para uso em múltiplas threads (check_same_thread=False).
    """
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if not cls._instance:
                cls._instance = super(DatabaseManager, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, 'initialized'):
            with self._lock:
                if not hasattr(self, 'initialized'):
                    self.config = ConfigManager()
                    
                    # --- CORREÇÃO APLICADA AQUI ---
                    # Define o caminho do banco de dados na pasta AppData
                    db_filename = self.config.get_db_config('path', fallback='social_database.db')
                    app_data_path = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
                    
                    if not os.path.exists(app_data_path):
                        os.makedirs(app_data_path, exist_ok=True)
                        
                    self.db_path = os.path.join(app_data_path, db_filename)
                    self._ensure_db_exists(db_filename)
                    
                    self.conn = None
                    self._connect()
                    self.create_tables()
                    self.initialized = True


    def _ensure_db_exists(self, db_filename):
        """
        Garante que o banco de dados exista na pasta AppData.
        Se não existir, copia da pasta de instalação (se for a primeira execução).
        """
        if not os.path.exists(self.db_path):
            logging.info(f"Banco de dados não encontrado em {self.db_path}. Verificando na pasta de instalação...")
            source_db_path = resource_path(db_filename)
            if os.path.exists(source_db_path):
                try:
                    shutil.copy2(source_db_path, self.db_path)
                    logging.info(f"Banco de dados copiado de {source_db_path} para {self.db_path}.")
                except Exception as e:
                    logging.error(f"Falha ao copiar o banco de dados: {e}")
            else:
                logging.warning(f"Banco de dados não encontrado na pasta de instalação. Um novo banco será criado em {self.db_path}.")
    
    # Localize a função _connect e adicione as linhas marcadas
    def _connect(self):
        """Cria a conexão com o banco de dados e registra funções customizadas."""
        try:
            # --- Início da Alteração ---
            # Registra os conversores para os tipos DATE e TIMESTAMP
            sqlite3.register_converter("DATE", _convert_date)
            sqlite3.register_converter("TIMESTAMP", _convert_datetime)
            # --- Fim da Alteração ---
            
            self.conn = sqlite3.connect(
                self.db_path,
                # A flag PARSE_DECLTYPES agora usará nossos conversores
                detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
                check_same_thread=False
            )
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON;")
            self.conn.create_function("unaccent", 1, _remove_accents_for_sqlite)
            logging.info("Conexão com o banco de dados estabelecida com sucesso.")
        except sqlite3.Error as e:
            logging.critical(f"Falha crítica ao conectar ao banco de dados: {e}")
            raise

    def _execute(self, query: str, params: Tuple = ()) -> sqlite3.Cursor:
        """Executa uma query de modificação (INSERT, UPDATE, DELETE)."""
        MAX_RETRIES = 5
        for attempt in range(MAX_RETRIES):
            try:
                with self.conn:
                    return self.conn.execute(query, params)
            except sqlite3.OperationalError as e:
                if "database is locked" in str(e) and attempt < MAX_RETRIES - 1:
                    time.sleep(0.1 * (attempt + 1))
                    logging.warning(f"Banco de dados bloqueado. Tentando novamente... ({attempt+1})")
                else:
                    logging.error(f"Erro operacional do SQLite: {e}")
                    raise
        raise RuntimeError(f"Não foi possível executar a query após {MAX_RETRIES} tentativas.")

    def _execute_transaction(self, queries: List[Tuple[str, Tuple]]):
        """Executa uma lista de queries de modificação em uma única transação."""
        MAX_RETRIES = 5
        for attempt in range(MAX_RETRIES):
            try:
                with self.conn:
                    cursor = self.conn.cursor()
                    for query, params in queries:
                        cursor.execute(query, params)
                return
            except sqlite3.OperationalError as e:
                if "database is locked" in str(e) and attempt < MAX_RETRIES - 1:
                    time.sleep(0.1 * (attempt + 1))
                    logging.warning(f"Banco de dados bloqueado na transação. Tentando novamente... ({attempt+1})")
                else:
                    logging.error(f"Erro operacional do SQLite na transação: {e}")
                    raise
        raise RuntimeError(f"Não foi possível executar a transação após {MAX_RETRIES} tentativas.")

    def _fetch(self, query: str, params: Tuple = (), fetch_type: str = 'all') -> Any:
        """Executa uma query de busca (SELECT) e retorna os resultados."""
        cursor = self.conn.execute(query, params)
        if fetch_type == 'one':
            result = cursor.fetchone()
            return dict(result) if result else None
        results = cursor.fetchall()
        return [dict(row) for row in results]

    def create_tables(self) -> None:
        """Cria ou verifica a existência de todas as tabelas e índices necessários."""
        queries = [
            """
            CREATE TABLE IF NOT EXISTS families (
                id INTEGER PRIMARY KEY, responsible_name TEXT NOT NULL, responsible_cpf TEXT NOT NULL UNIQUE,
                responsible_dob DATE NOT NULL, gender TEXT, responsible_nis TEXT UNIQUE, address TEXT,
                reference TEXT, per_capita_income REAL, phone TEXT, status TEXT DEFAULT 'Em Acompanhamento',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS members (
                id INTEGER PRIMARY KEY AUTOINCREMENT, family_id INTEGER NOT NULL, name TEXT NOT NULL,
                cpf TEXT NOT NULL UNIQUE, dob DATE NOT NULL, gender TEXT, nis TEXT UNIQUE, kinship TEXT,
                status TEXT DEFAULT 'Ativo', FOREIGN KEY (family_id) REFERENCES families (id) ON DELETE CASCADE
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS cadunico_individuals (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, nis TEXT UNIQUE, cpf TEXT NOT NULL UNIQUE,
                dob DATE NOT NULL, address TEXT, reference TEXT, observation TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """,
            "CREATE TABLE IF NOT EXISTS social_programs (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, description TEXT);",
            """
            CREATE TABLE IF NOT EXISTS family_programs (
                family_id INTEGER NOT NULL, program_id INTEGER NOT NULL, benefit_details TEXT, start_date DATE,
                PRIMARY KEY (family_id, program_id),
                FOREIGN KEY (family_id) REFERENCES families (id) ON DELETE CASCADE,
                FOREIGN KEY (program_id) REFERENCES social_programs (id) ON DELETE CASCADE
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS follow_ups (
                id INTEGER PRIMARY KEY AUTOINCREMENT, family_id INTEGER NOT NULL, follow_up_date DATE NOT NULL,
                description TEXT NOT NULL, professional_name TEXT, status TEXT DEFAULT 'Realizado',
                FOREIGN KEY (family_id) REFERENCES families (id) ON DELETE CASCADE
            );
            """,
            "CREATE TABLE IF NOT EXISTS audit_logs (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP, user TEXT, action TEXT NOT NULL, details TEXT);",
            "CREATE TABLE IF NOT EXISTS sync_queue (id INTEGER PRIMARY KEY AUTOINCREMENT, node TEXT NOT NULL, record_id TEXT, data_json TEXT, action TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);",
            "CREATE INDEX IF NOT EXISTS idx_families_cpf ON families(responsible_cpf);",
            "CREATE INDEX IF NOT EXISTS idx_families_nis ON families(responsible_nis);",
            "CREATE INDEX IF NOT EXISTS idx_members_family ON members(family_id);",
            "CREATE INDEX IF NOT EXISTS idx_members_cpf ON members(cpf);",
            "CREATE INDEX IF NOT EXISTS idx_cadunico_cpf ON cadunico_individuals(cpf);",
            "CREATE INDEX IF NOT EXISTS idx_followups_family ON follow_ups(family_id);",
        ]
        for query in queries:
            with timeit(f"Executando: {query[:60]}..."):
                self._execute(query)
        logging.info("Tabelas do banco de dados verificadas/criadas.")

    def _sql_unaccent(self, column_name: str) -> str:
        """
        Cria uma string SQL com nested REPLACE para remover acentos comuns.
        """
        base = f'LOWER({column_name})'
        replacements = {
            'á': 'a', 'à': 'a', 'ã': 'a', 'â': 'a',
            'é': 'e', 'ê': 'e',
            'í': 'i', 'ì': 'i',
            'ó': 'o', 'ô': 'o', 'õ': 'o',
            'ú': 'u', 'ü': 'u',
            'ç': 'c'
        }
        sql = base
        for accented, unaccented in replacements.items():
            sql = f"REPLACE({sql}, '{accented}', '{unaccented}')"
        return sql


    # --- CRUD e outros métodos (Refatorados para usar a nova arquitetura) ---
    
    def get_family_by_id(self, family_id: int) -> Optional[Dict]:
        """Busca família por ID."""
        with timeit(f"get_family_by_id({family_id})"):
            return self._fetch("SELECT * FROM families WHERE id = ?", (family_id,), fetch_type='one')

    # --- CRUD para Famílias ---
    def add_family(self, family_data: Dict) -> Optional[int]:
        """Adiciona nova família."""
        with timeit("add_family"):
            query = """
            INSERT INTO families (id, responsible_name, responsible_cpf, responsible_dob, gender, responsible_nis, per_capita_income, address, reference, phone, status, created_at, updated_at) 
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            now = datetime.now()
            nis = family_data.get('responsible_nis') or None
            family_id = int(family_data.get('id', int(time.time() * 1000)))  # Garante que o ID seja único e baseado no timestamp
            params = (
                family_id, family_data['responsible_name'], family_data['responsible_cpf'], family_data['responsible_dob'],
                family_data.get('gender'), nis, family_data.get('per_capita_income', 0.0),
                family_data.get('address'), family_data.get('reference'), family_data.get('phone'),
                family_data.get('status', 'Em Acompanhamento'), now, now
            )
            self._execute(query, params)
            full_details = self.get_full_family_details(family_id)
            self.add_to_sync_queue('families', family_id, full_details)
            SignalManager().data_synced.emit()
            return family_id

    def update_family(self, family_id: int, family_data: Dict) -> None:
        """Atualiza família existente."""
        with timeit("update_family"):
            family_data['updated_at'] = datetime.now()
            query = """
            UPDATE families SET responsible_name=?, responsible_cpf=?, responsible_dob=?, gender=?, responsible_nis=?, per_capita_income=?, address=?, reference=?, phone=?, status=?, updated_at=? 
            WHERE id=?
            """
            nis = family_data.get('responsible_nis') or None
            params = (
                family_data['responsible_name'], family_data['responsible_cpf'], family_data['responsible_dob'],
                family_data.get('gender'), nis, family_data.get('per_capita_income', 0.0),
                family_data.get('address'), family_data.get('reference'), family_data.get('phone'),
                family_data.get('status'), family_data['updated_at'], family_id
            )
            self._execute(query, params)
            full_details = self.get_full_family_details(family_id)
            self.add_to_sync_queue('families', family_id, full_details)
            SignalManager().data_synced.emit()

    def delete_family(self, family_id: int) -> None:
        """Exclui uma família e suas associações."""
        with timeit(f"delete_family({family_id})"):
            self._execute("DELETE FROM families WHERE id = ?", (family_id,))
            self.add_to_sync_queue('families', family_id, None)
            self.add_to_sync_queue('family_programs', family_id, None)
            SignalManager().data_synced.emit()
    
    def get_family_by_id(self, family_id: int) -> Optional[Dict]:
        return self._fetch("SELECT * FROM families WHERE id = ?", (family_id,), fetch_type='one')

    def get_family_by_cpf(self, cpf: str) -> Optional[Dict]:
        return self._fetch("SELECT * FROM families WHERE responsible_cpf = ?", (cpf,), fetch_type='one')

    def get_family_by_nis(self, nis: str) -> Optional[Dict]:
        return self._fetch("SELECT * FROM families WHERE responsible_nis = ?", (nis,), fetch_type='one')

    def get_all_families(self) -> List[Dict]:
        """Retorna todas as famílias com contagem de membros ativos."""
        return self.search_families() # Chama a busca sem filtros
    
    def search_families(self, search_term: str = "", status_filter: str = "Todos", first_childhood_filter: str = "Todos") -> List[Dict]:
        """
        Busca e filtra famílias com base em múltiplos critérios de forma eficiente.
        """
        with timeit(f"search_families(term='{search_term}', status='{status_filter}', childhood='{first_childhood_filter}')"):
            base_query = """
                SELECT f.*, 
                    (SELECT COUNT(m.id) FROM members m WHERE m.family_id = f.id AND m.status = 'Ativo') + 1 as member_count 
                FROM families f
            """
            
            conditions = []
            params = []

            # Filtro por termo de busca (Nome ou CPF do responsável)
            if search_term:
                conditions.append("(unaccent(f.responsible_name) LIKE ? OR f.responsible_cpf LIKE ?)")
                params.extend([f"%{remove_accents(search_term.lower())}%", f"%{''.join(filter(str.isdigit, search_term))}%"])

            # Filtro por status
            if status_filter != "Todos":
                conditions.append("f.status = ?")
                params.append(status_filter)

            # Filtro por Primeira Infância (0-6 anos), verificando responsáveis e membros
            age_check_subquery = """
                SELECT id FROM families WHERE (strftime('%Y', 'now') - strftime('%Y', responsible_dob) - (strftime('%m-%d', 'now') < strftime('%m-%d', responsible_dob))) BETWEEN 0 AND 6
                UNION
                SELECT family_id FROM members WHERE (strftime('%Y', 'now') - strftime('%Y', dob) - (strftime('%m-%d', 'now') < strftime('%m-%d', dob))) BETWEEN 0 AND 6
            """
            if first_childhood_filter == "Sim":
                conditions.append(f"f.id IN ({age_check_subquery})")
            elif first_childhood_filter == "Não":
                conditions.append(f"f.id NOT IN ({age_check_subquery})")

            # Monta a query final
            if conditions:
                base_query += " WHERE " + " AND ".join(conditions)
            
            base_query += " ORDER BY f.responsible_name ASC"

            return self._fetch(base_query, tuple(params), fetch_type='all')

    # --- INÍCIO DA NOVA FUNÇÃO DE BUSCA ---
    def search_all_people(self, search_term: str) -> List[Dict]:
        """
        Busca abrangente por pessoas (responsáveis e membros) no sistema.
        Busca por nome, CPF ou NIS.
        Retorna uma lista de dicionários, cada um representando uma pessoa encontrada.
        """
        if not search_term:
            return []

        # Limpa e prepara o termo de busca para CPF/NIS e para nome (case-insensitive)
        clean_term = ''.join(filter(str.isdigit, search_term))
        accent_insensitive_term = f"%{remove_accents(search_term.lower())}%"

        query = """
        SELECT
            f.id as family_id,
            f.responsible_name,
            'Responsável' as kinship,
            f.responsible_name as person_name,
            f.responsible_cpf as person_cpf,
            f.responsible_nis as person_nis,
            f.status as family_status
        FROM families f
        WHERE
            unaccent(f.responsible_name) LIKE ? OR
            f.responsible_cpf = ? OR
            (f.responsible_nis IS NOT NULL AND f.responsible_nis = ?)

        UNION

        SELECT
            m.family_id,
            f.responsible_name,
            m.kinship,
            m.name as person_name,
            m.cpf as person_cpf,
            m.nis as person_nis,
            f.status as family_status
        FROM members m
        JOIN families f ON m.family_id = f.id
        WHERE
            (unaccent(m.name) LIKE ? OR
            m.cpf = ? OR
            (m.nis IS NOT NULL AND m.nis = ?)) AND m.status = 'Ativo'
        """
        # Adiciona uma verificação para não buscar por NIS vazio
        params = (
            accent_insensitive_term,
            clean_term,
            clean_term if clean_term else 'INVALID_NIS', # Evita match com NIS nulos
            accent_insensitive_term,
            clean_term,
            clean_term if clean_term else 'INVALID_NIS'
        )

        with timeit(f"search_all_people(term='{search_term}')"):
            return self._fetch(query, params, fetch_type='all')
    # --- FIM DA NOVA FUNÇÃO DE BUSCA ---

    def sync_full_family_data(self, family_id: int) -> None:
        """Envia dados completos da família para o Firebase."""
        # Verificar se já existem operações pendentes para esta família
        pending = self._fetch(
            "SELECT COUNT(*) as count FROM sync_queue WHERE node = ? AND record_id = ?",
            ('families', str(family_id)),
            fetch='one'
        )
        
        if pending and pending['count'] > 0:
            logging.debug(f"Ignorando sincronização completa para família {family_id}: operações pendentes")
            return
        
        with timeit("sync_full_family_data"):
            family_data = self.get_family_by_id(family_id)
            
            if family_data:
                full_data = dict(family_data)
                
                members_data = self.get_members_by_family_id(family_id)
                full_data['members'] = [self._serialize_for_firebase(m) for m in members_data] if members_data else []
                
                follow_ups_data = self.get_follow_ups_by_family_id(family_id)
                full_data['follow_ups'] = [self._serialize_for_firebase(f) for f in follow_ups_data] if follow_ups_data else []
                
                serialized_full_data = self._serialize_for_firebase(full_data)
                FirebaseSyncService().add_to_sync_queue('families', family_id, serialized_full_data)
            

                
    def sync_all_members_to_firebase(self):
        """Sincroniza todos os membros com o Firebase (para migração)"""
        with timeit("sync_all_members_to_firebase"):
            members = self._fetch(
                "SELECT * FROM members WHERE status != 'Excluído'",
                fetch='all'
            )
            
            for member in members:
                FirebaseSyncService().add_to_sync_queue(
                    'members', 
                    str(member['id']), 
                    self._serialize_for_firebase(member)
            )



    # --- CRUD para Membros ---
    def add_member(self, member_data: Dict) -> Optional[int]:
        """Adiciona um novo membro."""
        with timeit("add_member"):
            query = "INSERT INTO members (family_id, name, cpf, dob, gender, nis, kinship, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
            nis = member_data.get('nis') or None
            params = (
                member_data['family_id'], member_data['name'], member_data['cpf'], member_data['dob'],
                member_data.get('gender'), nis, member_data.get('kinship'),
                member_data.get('status', 'Ativo')
            )
            cursor = self._execute(query, params)
            new_id = cursor.lastrowid
            if new_id:
                family_id = member_data['family_id']
                full_details = self.get_full_family_details(family_id)
                self.add_to_sync_queue('families', family_id, full_details)
                SignalManager().data_synced.emit()
            return new_id

    def update_member(self, member_id: int, member_data: Dict):
        """Atualiza um membro."""
        with timeit(f"update_member({member_id})"):
            query = "UPDATE members SET name=?, cpf=?, dob=?, gender=?, nis=?, kinship=?, status=? WHERE id=?"
            nis = member_data.get('nis') or None
            params = (
                member_data['name'], member_data['cpf'], member_data['dob'], member_data.get('gender'),
                nis, member_data.get('kinship'), member_data.get('status'), member_id
            )
            self._execute(query, params)
            family_id = member_data['family_id']
            full_details = self.get_full_family_details(family_id)
            self.add_to_sync_queue('families', family_id, full_details)
            SignalManager().data_synced.emit()

    def delete_member(self, member_id: int):
        """Deleta um membro."""
        with timeit(f"delete_member({member_id})"):
            member = self.get_member_by_id(member_id)
            if member:
                family_id = member['family_id']
                self._execute("DELETE FROM members WHERE id = ?", (member_id,))
                full_details = self.get_full_family_details(family_id)
                self.add_to_sync_queue('families', family_id, full_details)
                SignalManager().data_synced.emit()

    def get_member_by_id(self, member_id: int) -> Optional[Dict]:
        return self._fetch("SELECT * FROM members WHERE id = ?", (member_id,), fetch_type='one')

    def get_member_by_cpf(self, cpf: str) -> Optional[Dict]:
        return self._fetch("SELECT * FROM members WHERE cpf = ? AND status = 'Ativo'", (cpf,), fetch_type='one')

    def get_member_by_nis(self, nis: str) -> Optional[Dict]:
        if not nis: return None
        return self._fetch("SELECT * FROM members WHERE nis = ? AND status = 'Ativo'", (nis,), fetch_type='one')

    def get_members_by_family_id(self, family_id: int, include_deleted: bool = False) -> List[Dict]:
        """Retorna todos os membros de uma família, com opção de incluir excluídos."""
        with timeit(f"get_members_by_family_id({family_id})"):
            query = "SELECT * FROM members WHERE family_id = ?"
            if not include_deleted:
                query += " AND status != 'Excluído'"
            query += " ORDER BY dob ASC" 
            return self._fetch(query, (family_id,), fetch_type='all')

    def has_spouse(self, family_id: int, member_id_to_exclude: Optional[int] = None) -> bool:
        """Verifica se a família tem cônjuge."""
        query = "SELECT COUNT(id) as count FROM members WHERE family_id = ? AND kinship = 'Cônjuge' AND status = 'Ativo'"
        params = [family_id]
        if member_id_to_exclude:
            query += " AND id != ?"
            params.append(member_id_to_exclude)
        result = self._fetch(query, tuple(params), fetch_type='one')
        return result and result.get('count', 0) > 0


    # --- CRUD para CadÚnico ---
    def add_cadunico_individual(self, data: Dict) -> Optional[int]:
        """Adiciona um novo indivíduo ao CadÚnico e enfileira para sincronização."""
        with timeit("add_cadunico_individual"):
            query = "INSERT INTO cadunico_individuals (id, name, nis, cpf, dob, address, reference, observation, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            now = datetime.now()
            individual_id = int(data.get('id', int(time.time() * 1000)))
            params = (
                individual_id, data['name'], data.get('nis'), data['cpf'], data['dob'], 
                data.get('address'), data.get('reference'), data.get('observation'), now, now
            )
            self._execute(query, params)
            full_data = self.get_cadunico_individual_by_id(individual_id)
            if full_data:
                self.add_to_sync_queue('cadunico_individuals', individual_id, full_data)
                SignalManager().data_synced.emit()
            return individual_id

    def update_cadunico_individual(self, individual_id: int, data: Dict):
        """Atualiza um indivíduo do CadÚnico e enfileira para sincronização."""
        with timeit(f"update_cadunico_individual({individual_id})"):
            data['updated_at'] = datetime.now()
            query = "UPDATE cadunico_individuals SET name=?, nis=?, cpf=?, dob=?, address=?, reference=?, observation=?, updated_at=? WHERE id=?"
            params = (
                data['name'], data.get('nis'), data['cpf'], data['dob'], 
                data.get('address'), data.get('reference'), data.get('observation'), 
                data['updated_at'], individual_id
            )
            self._execute(query, params)
            full_data = self.get_cadunico_individual_by_id(individual_id)
            if full_data:
                self.add_to_sync_queue('cadunico_individuals', individual_id, full_data)
                SignalManager().data_synced.emit()

    def delete_cadunico_individual(self, individual_id: int):
        """Deleta um indivíduo do CadÚnico e enfileira para sincronização."""
        with timeit(f"delete_cadunico_individual({individual_id})"):
            self._execute("DELETE FROM cadunico_individuals WHERE id = ?", (individual_id,))
            self.add_to_sync_queue('cadunico_individuals', individual_id, None)
            SignalManager().data_synced.emit()
            

    def get_cadunico_individual_by_id(self, individual_id: int) -> Optional[Dict]:
        return self._fetch("SELECT * FROM cadunico_individuals WHERE id = ?", (individual_id,), fetch_type='one')

    def get_cadunico_individual_by_cpf(self, cpf: str) -> Optional[Dict]:
        """Busca um indivíduo do CadÚnico pelo CPF."""
        return self._fetch("SELECT * FROM cadunico_individuals WHERE cpf = ?", (cpf,), fetch_type='one')
    
    # --- MÉTODO ADICIONADO PARA CORRIGIR O ERRO ---
    def get_cadunico_individual_by_nis(self, nis: str) -> Optional[Dict]:
        """Busca um indivíduo do CadÚnico pelo NIS."""
        if not nis: return None
        return self._fetch("SELECT * FROM cadunico_individuals WHERE nis = ?", (nis,), fetch_type='one')

    def get_all_cadunico_individuals(self) -> List[Dict]:
        return self._fetch("SELECT * FROM cadunico_individuals ORDER BY name ASC", fetch_type='all')
    

    # --- CRUD para Acompanhamentos ---
    def add_follow_up(self, data: Dict) -> Optional[int]:
        """Adiciona um novo acompanhamento."""
        with timeit("add_follow_up"):
            query = "INSERT INTO follow_ups (family_id, follow_up_date, description, professional_name, status) VALUES (?, ?, ?, ?, ?)"
            params = (data['family_id'], data['follow_up_date'], data['description'], data.get('professional_name', ''), data.get('status', 'Realizado'))
            cursor = self._execute(query, params)
            new_id = cursor.lastrowid
            if new_id:
                family_id = data['family_id']
                full_details = self.get_full_family_details(family_id)
                self.add_to_sync_queue('families', family_id, full_details)
                SignalManager().follow_up_added.emit(family_id)
            return new_id
            
    def update_follow_up(self, follow_up_id: int, data: Dict):
        follow_up = self.get_follow_up_by_id(follow_up_id)
        if not follow_up: return
        family_id = follow_up['family_id']
        query = "UPDATE follow_ups SET follow_up_date = ?, description = ?, professional_name = ?, status = ? WHERE id = ?"
        params = (data['follow_up_date'], data['description'], data.get('professional_name', ''), data.get('status', 'Realizado'), follow_up_id)
        self._execute(query, params)
        full_details = self.get_full_family_details(family_id)
        self.add_to_sync_queue('families', family_id, full_details)
        SignalManager().follow_up_updated.emit(family_id, follow_up_id)

    def delete_follow_up(self, follow_up_id: int):
        follow_up = self.get_follow_up_by_id(follow_up_id)
        if not follow_up: return
        family_id = follow_up['family_id']
        self._execute("DELETE FROM follow_ups WHERE id = ?", (follow_up_id,))
        full_details = self.get_full_family_details(family_id)
        self.add_to_sync_queue('families', family_id, full_details)
        SignalManager().follow_up_deleted.emit(family_id, follow_up_id)
        

    def get_follow_up_by_id(self, follow_up_id: int) -> Optional[Dict]:
        return self._fetch("SELECT * FROM follow_ups WHERE id = ?", (follow_up_id,), fetch_type='one')

    def get_follow_ups_by_family_id(self, family_id: int) -> List[Dict]:
        return self._fetch("SELECT * FROM follow_ups WHERE family_id = ? ORDER BY follow_up_date DESC", (family_id,), fetch_type='all')




    # --- CRUD para Programas Sociais e Associações ---
    def add_social_program(self, data: Dict) -> Optional[int]:
        """Adiciona um novo programa social e enfileira para sincronização."""
        with timeit("add_social_program"):
            query = "INSERT INTO social_programs (name, description) VALUES (?, ?)"
            params = (data['name'], data.get('description', ''))
            cursor = self._execute(query, params)
            new_id = cursor.lastrowid
            if new_id:
                program_data = self.get_social_program_by_id(new_id)
                if program_data:
                    self.add_to_sync_queue('social_programs', new_id, program_data)
                    SignalManager().data_synced.emit()
            return new_id

    def update_social_program(self, program_id: int, data: Dict):
        """Atualiza um programa social e enfileira para sincronização."""
        with timeit(f"update_social_program({program_id})"):
            query = "UPDATE social_programs SET name = ?, description = ? WHERE id = ?"
            params = (data['name'], data.get('description', ''), program_id)
            self._execute(query, params)
            updated_data = self.get_social_program_by_id(program_id)
            if updated_data:
                self.add_to_sync_queue('social_programs', program_id, updated_data)
                SignalManager().data_synced.emit()

    def delete_social_program(self, program_id: int):
        """Deleta um programa social e enfileira para sincronização."""
        with timeit(f"delete_social_program({program_id})"):
            # A exclusão em cascata cuidará das associações em 'family_programs'
            self._execute("DELETE FROM social_programs WHERE id = ?", (program_id,))
            self.add_to_sync_queue('social_programs', program_id, None)
            SignalManager().data_synced.emit()
            
    def get_social_program_by_id(self, program_id: int) -> Optional[Dict]:
        return self._fetch("SELECT * FROM social_programs WHERE id = ?", (program_id,), fetch_type='one')

    def get_all_social_programs(self) -> List[Dict]:
        return self._fetch("SELECT * FROM social_programs ORDER BY name ASC", fetch_type='all')
    
    def get_family_associations(self, family_id: int) -> List[Dict]:
        query = """
        SELECT fp.program_id, sp.name as program_name, fp.benefit_details, fp.start_date
        FROM family_programs fp JOIN social_programs sp ON fp.program_id = sp.id
        WHERE fp.family_id = ? ORDER BY sp.name ASC
        """
        return self._fetch(query, (family_id,), fetch_type='all')

    def update_family_associations(self, family_id: int, selected_program_ids: List[int], new_details: Dict):
        """Atualiza as associações de programas de uma família, preservando dados existentes."""
        with timeit(f"update_family_associations({family_id})"):
            current_associations = {assoc['program_id']: assoc for assoc in self.get_family_associations(family_id)}
            
            queries_to_run = [("DELETE FROM family_programs WHERE family_id = ?", (family_id,))]
            
            for program_id in selected_program_ids:
                details = current_associations.get(program_id, {}).get('benefit_details', new_details.get('benefit_details', ''))
                start_date = current_associations.get(program_id, {}).get('start_date', new_details.get('start_date', date.today()))
                
                queries_to_run.append((
                    "INSERT INTO family_programs (family_id, program_id, benefit_details, start_date) VALUES (?, ?, ?, ?)",
                    (family_id, program_id, details, start_date)
                ))
            
            if queries_to_run:
                self._execute_transaction(queries_to_run)
            
            updated_associations = {str(assoc['program_id']): self._serialize_for_firebase(assoc) for assoc in self.get_family_associations(family_id)}
            self.add_to_sync_queue('family_programs', family_id, updated_associations)
            SignalManager().data_synced.emit()


    # --- Métodos para Dashboard e Relatórios ---
    def get_dashboard_stats(self) -> Dict[str, int]:
        """Retorna estatísticas para dashboard."""
        with timeit("get_dashboard_stats"):
            stats = {}
            result = self._fetch("SELECT COUNT(id) as count FROM families", fetch_type='one')
            stats['total_families'] = result.get('count', 0) if result else 0
            
            result = self._fetch("SELECT COUNT(id) as count FROM follow_ups", fetch_type='one')
            stats['total_follow_ups'] = result.get('count', 0) if result else 0
            
            last_month = date.today() - timedelta(days=30)
            result = self._fetch("SELECT COUNT(id) as count FROM follow_ups WHERE follow_up_date >= ?", (last_month.isoformat(),), fetch_type='one')
            stats['follow_ups_last_month'] = result.get('count', 0) if result else 0
            
            stats['first_childhood_count'] = len(self.get_first_childhood_members_details() or [])
            return stats

    def get_first_childhood_members_details(self) -> List[Dict]:
        """
        Busca detalhes de todas as crianças (membros e responsáveis) na primeira infância (0-6 anos).
        --- CORREÇÃO: Garante que 'member_count' seja incluído. ---
        """
        with timeit("get_first_childhood_members_details"):
            # Primeiro, busca todas as famílias com a contagem de membros
            all_families_with_count = self.get_all_families()
            family_details_cache = {f['id']: f for f in all_families_with_count}

            all_people = []
            # Busca responsáveis
            resp_query = "SELECT id as family_id, responsible_name as name, responsible_cpf as cpf, responsible_dob as dob, 'Responsável' as kinship FROM families"
            all_people.extend(self._fetch(resp_query))
            # Busca membros
            member_query = "SELECT family_id, name, cpf, dob, kinship FROM members WHERE status = 'Ativo'"
            all_people.extend(self._fetch(member_query))

            result_children = []
            for person in all_people:
                age = calculate_age(person['dob'])
                if 0 <= age <= 6:
                    family_id = person['family_id']
                    family = family_details_cache.get(family_id)
                    if family:
                        child_details = {
                            'child_name': person['name'],
                            'child_age': age,
                            'child_cpf': person.get('cpf', ''),
                            'kinship': person.get('kinship', ''),
                            'family_id': family_id,
                            'responsible_name': family['responsible_name'],
                            'address': family.get('address', 'N/A'),
                            'member_count': family.get('member_count', 'N/A') # Adicionado
                        }
                        result_children.append(child_details)
            return result_children
        
    def get_families_by_program_id(self, program_id: int) -> List[Dict]:
        """
        Busca todas as famílias associadas a um programa social específico.
        """
        with timeit(f"get_families_by_program_id({program_id})"):
            query = """
                SELECT f.*,
                    (SELECT COUNT(m.id) FROM members m WHERE m.family_id = f.id AND m.status = 'Ativo') + 1 as member_count
                FROM families f
                JOIN family_programs fp ON f.id = fp.family_id
                WHERE fp.program_id = ?
                ORDER BY f.responsible_name ASC
            """
            return self._fetch(query, (program_id,), fetch_type='all')
    
    
    # --- Gerenciamento da Fila de Sincronização ---
    def add_to_sync_queue(self, node: str, record_id: Optional[Union[int, str]], data: Optional[Dict]) -> None:
        """Adiciona operação à fila de sincronização local."""
        record_id_str = str(record_id) if record_id is not None else None
        data_json = json.dumps(self._serialize_for_firebase(data)) if data is not None else None
        action = 'DELETE' if data is None else 'SET'
        
        query = "INSERT INTO sync_queue (node, record_id, data_json, action) VALUES (?, ?, ?, ?)"
        self._execute(query, (node, record_id_str, data_json, action))
        FirebaseSyncService().process_sync_queue()

    def get_pending_sync_items(self) -> List[Dict]:
        """Retorna itens pendentes de sincronização do banco local."""
        return self._fetch("SELECT * FROM sync_queue ORDER BY created_at ASC", fetch_type='all')

    def remove_from_sync_queue(self, item_id: int) -> None:
        """Remove item da fila de sincronização local."""
        if item_id == -1: return
        self._execute("DELETE FROM sync_queue WHERE id = ?", (item_id,))    

    # --- Sincronização e Utilitários ---
    def _serialize_for_firebase(self, record: Union[Dict, sqlite3.Row]) -> Dict:
        """Serializa dados para formato compatível com Firebase."""
        serialized = {}
        if isinstance(record, sqlite3.Row): record = dict(record)
        if isinstance(record, dict):
            for key, value in record.items():
                if isinstance(value, (datetime, date)):
                    serialized[key] = value.isoformat()
                else:
                    serialized[key] = value
        return serialized

    # --- MÉTODO CORRIGIDO PARA GERAR RELATÓRIOS ---
    def get_full_family_details(self, family_id: int) -> Optional[Dict]:
        """
        Retorna todos os detalhes de uma família, com a estrutura correta
        para o gerador de relatórios e para a sincronização.
        """
        with timeit(f"get_full_family_details({family_id})"):
            family = self.get_family_by_id(family_id)
            if not family: return None
            
            members = self.get_members_by_family_id(family_id)
            follow_ups = self.get_follow_ups_by_family_id(family_id)
            programs = self.get_family_associations(family_id)
            
            # Estrutura para o gerador de relatórios
            return {
                'family': self._serialize_for_firebase(family),
                'members': [self._serialize_for_firebase(m) for m in members] if members else [],
                'follow_ups': [self._serialize_for_firebase(f) for f in follow_ups] if follow_ups else [],
                'programs': [self._serialize_for_firebase(p) for p in programs] if programs else {}
            }

            
    # --- NOVO MÉTODO PARA EXPORTAÇÃO EM MASSA ---
    def get_all_families_full_details(self) -> List[Dict]:
        """
        Busca os detalhes completos (família, membros, acompanhamentos) de TODAS as famílias.
        """
        with timeit("get_all_families_full_details"):
            all_details = []
            all_families = self.get_all_families()
            for family in all_families:
                details = self.get_full_family_details(family['id'])
                if details:
                    all_details.append(details)
            return all_details

    def add_or_update_family_from_firebase(self, family_id: int, data: Dict):
        """Adiciona ou atualiza família local a partir de dados do Firebase em uma única transação."""
        logging.debug(f"Sincronizando família do Firebase para local. ID: {family_id}")
        
        family_data = {k: v for k, v in data.items() if k not in ['members', 'follow_ups', 'programs', 'id']}
        columns = ', '.join(family_data.keys())
        placeholders = ', '.join(['?'] * len(family_data))
        family_query = f"INSERT OR REPLACE INTO families (id, {columns}) VALUES (?, {placeholders})"
        family_params = (family_id,) + tuple(family_data.values())
        
        queries_to_run = [(family_query, family_params)]
        queries_to_run.append(("DELETE FROM members WHERE family_id = ?", (family_id,)))
        queries_to_run.append(("DELETE FROM follow_ups WHERE family_id = ?", (family_id,)))
        queries_to_run.append(("DELETE FROM family_programs WHERE family_id = ?", (family_id,)))

        if 'members' in data and data['members']:
            for member_id, member in data['members'].items():
                member['family_id'] = family_id
                member['id'] = int(member_id)
                mem_cols = ', '.join(member.keys())
                mem_placeholders = ', '.join(['?'] * len(member))
                mem_query = f"INSERT INTO members ({mem_cols}) VALUES ({mem_placeholders})"
                queries_to_run.append((mem_query, tuple(member.values())))

        if 'follow_ups' in data and data['follow_ups']:
            for fu_id, follow_up in data['follow_ups'].items():
                follow_up['family_id'] = family_id
                follow_up['id'] = int(fu_id)
                fu_cols = ', '.join(follow_up.keys())
                fu_placeholders = ', '.join(['?'] * len(follow_up))
                fu_query = f"INSERT INTO follow_ups ({fu_cols}) VALUES ({fu_placeholders})"
                queries_to_run.append((fu_query, tuple(follow_up.values())))
        
        try:
            self._execute_transaction(queries_to_run)
            logging.info(f"Família ID {family_id} sincronizada com sucesso do Firebase para o banco local.")
        except Exception as e:
            logging.error(f"Erro ao sincronizar família ID {family_id} do Firebase: {e}")
            
            
            
    def delete_family_from_firebase(self, family_id: int):
        """Exclui família local por evento do Firebase."""
        with timeit(f"delete_family_from_firebase({family_id})"):
            self._execute("DELETE FROM families WHERE id = ?", (family_id,))
            
            
    # --- NOVOS MÉTODOS PARA RESOLUÇÃO DE CONFLITOS ---
# --- NOVOS MÉTODOS PARA RESOLUÇÃO DE CONFLITOS ---

    def handle_firebase_update(self, node: str, record_id: str, firebase_data: dict):
        """Processa uma atualização vinda do Firebase, comparando timestamps."""
        if not firebase_data or 'updated_at' not in firebase_data:
            logging.warning(f"Ignorando atualização do Firebase sem dados ou timestamp: {node}/{record_id}")
            return

        try:
            record_id_int = int(record_id)
            firebase_timestamp = datetime.fromisoformat(firebase_data['updated_at'].split('.')[0])
            
            local_record = None
            if node == 'families': local_record = self.get_family_by_id(record_id_int)
            elif node == 'cadunico_individuals': local_record = self.get_cadunico_individual_by_id(record_id_int)

            if not local_record:
                logging.info(f"Novo registro do Firebase. Adicionando localmente: {node}/{record_id}")
                if node == 'families': self.add_or_update_family_from_firebase(record_id_int, firebase_data)
                elif node == 'cadunico_individuals': self.add_or_update_cadunico_from_firebase(record_id_int, firebase_data)
                return

            local_timestamp = local_record.get('updated_at')
            if not local_timestamp or firebase_timestamp > local_timestamp:
                logging.info(f"Dados do Firebase são mais recentes. Atualizando local: {node}/{record_id}")
                if node == 'families': self.add_or_update_family_from_firebase(record_id_int, firebase_data)
                elif node == 'cadunico_individuals': self.add_or_update_cadunico_from_firebase(record_id_int, firebase_data)
            else:
                logging.info(f"Ignorando atualização do Firebase. Dado local é mais recente: {node}/{record_id}")

        except Exception as e:
            logging.error(f"Erro ao manusear atualização do Firebase para {node}/{record_id}: {e}")

    def handle_firebase_delete(self, node: str, record_id: str):
        """Processa uma exclusão vinda do Firebase."""
        try:
            record_id_int = int(record_id)
            if node == 'families': self.delete_family_from_firebase(record_id_int)
            elif node == 'cadunico_individuals': self.delete_cadunico_from_firebase(record_id_int)
            logging.info(f"Registro deletado localmente por evento do Firebase: {node}/{record_id}")
        except Exception as e:
            logging.error(f"Erro ao deletar registro do Firebase {node}/{record_id}: {e}")
            
            
    # --- MÉTODOS AUXILIARES PARA SINCRONIZAÇÃO (Firebase -> Local) ---

    def add_or_update_cadunico_from_firebase(self, individual_id: int, data: dict):
        """Adiciona ou atualiza um indivíduo do CadÚnico a partir dos dados do Firebase."""
        query = """
        INSERT OR REPLACE INTO cadunico_individuals 
            (id, name, nis, cpf, dob, address, reference, observation, updated_at) 
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        params = (
            individual_id, data.get('name'), data.get('nis'), data.get('cpf'),
            data.get('dob'), data.get('address'), data.get('reference'),
            data.get('observation'), data.get('updated_at')
        )
        self._execute(query, params)

    def delete_cadunico_from_firebase(self, individual_id: int):
        """Exclui um indivíduo do CadÚnico por evento do Firebase."""
        self._execute("DELETE FROM cadunico_individuals WHERE id = ?", (individual_id,))



    def add_or_update_social_program_from_firebase(self, program_id: int, data: dict):
        """Adiciona ou atualiza um programa social a partir dos dados do Firebase."""
        query = "INSERT OR REPLACE INTO social_programs (id, name, description) VALUES (?, ?, ?)"
        params = (program_id, data.get('name'), data.get('description'))
        self._execute(query, params)

    def delete_social_program_from_firebase(self, program_id: int):
        """Exclui um programa social por evento do Firebase."""
        # A exclusão em cascata (ON DELETE CASCADE) cuidará das associações em 'family_programs'
        self._execute("DELETE FROM social_programs WHERE id = ?", (program_id,))
    def close_connection(self) -> None:
        """Fecha a conexão com o banco de dados ao encerrar a aplicação."""
        if self.conn:
            self.conn.close()
            logging.info("Conexão com o banco de dados fechada.")
