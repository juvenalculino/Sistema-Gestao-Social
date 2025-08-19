# -*- coding: utf-8 -*-

"""
Módulo Gerenciador de Backup - Aprimorado

Este módulo foi refatorado para incluir:
- Uso da API de Backup Online do SQLite para garantir a integridade dos dados.
- Uma política de retenção para limpar backups antigos automaticamente.
- Funcionalidade para listar e restaurar backups.
"""

import os
import sqlite3
import logging
import shutil
from datetime import datetime
import schedule
import time
from app.utils.config_manager import ConfigManager

class BackupError(Exception):
    """Exceção customizada para erros durante o processo de backup."""
    def __init__(self, message, original_exception=None):
        super().__init__(message)
        self.original_exception = original_exception
        logging.error(f"BackupError: {message}")
        if original_exception:
            logging.error(f"Exceção original: {original_exception}")

class BackupManager:
    """
    Gerencia a criação e restauração de backups do banco de dados de forma segura.
    """
    def __init__(self):
        self.config = ConfigManager()
        self.db_path = self.config.get_db_config('path')
        self.backup_dir = self.config.get_db_config('backup_path')
        self.last_backup_file = os.path.join(self.backup_dir, 'last_backup.txt')
        
    def _ensure_backup_dir_exists(self):
        """Garante que o diretório de backup exista, criando-o se necessário."""
        if not os.path.exists(self.backup_dir):
            os.makedirs(self.backup_dir, exist_ok=True)

    def create_manual_backup(self, backup_filepath):
        """
        Cria um backup do banco de dados usando a API de Backup Online do SQLite.
        """
        self._ensure_backup_dir_exists()
        source_conn, backup_conn = None, None
        try:
            source_conn = sqlite3.connect(self.db_path)
            backup_conn = sqlite3.connect(backup_filepath)
            with backup_conn:
                source_conn.backup(backup_conn)
            logging.info(f"Backup criado com sucesso em: {backup_filepath}")
            self._update_last_backup_timestamp()
        except sqlite3.Error as e:
            raise BackupError(f"Erro de banco de dados ao criar backup: {e}", e)
        finally:
            if source_conn: source_conn.close()
            if backup_conn: backup_conn.close()

    def _create_automatic_backup(self):
        """Cria um backup automático e limpa os backups antigos."""
        self._ensure_backup_dir_exists()
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        backup_filename = f"backup_auto_{timestamp}.db"
        backup_filepath = os.path.join(self.backup_dir, backup_filename)
        try:
            logging.info("Iniciando processo de backup automático...")
            self.create_manual_backup(backup_filepath)
            self._cleanup_old_backups()
        except BackupError as e:
            logging.error(f"Falha no processo de backup automático: {e}")

    def _cleanup_old_backups(self, days_to_keep=7):
        """Remove backups automáticos mais antigos, mantendo os N mais recentes."""
        self._ensure_backup_dir_exists()
        logging.info(f"Iniciando limpeza de backups. Mantendo os {days_to_keep} mais recentes.")
        try:
            backup_files = [
                (os.path.join(self.backup_dir, f), os.path.getmtime(os.path.join(self.backup_dir, f)))
                for f in os.listdir(self.backup_dir)
                if f.startswith("backup_") and f.endswith(".db")
            ]
            backup_files.sort(key=lambda x: x[1], reverse=True)
            for file_path, _ in backup_files[days_to_keep:]:
                os.remove(file_path)
                logging.info(f"Backup antigo removido: {os.path.basename(file_path)}")
        except Exception as e:
            logging.error(f"Erro durante a limpeza de backups antigos: {e}")

    # --- NOVOS MÉTODOS PARA RESTAURAÇÃO ---
    def list_available_backups(self):
        """Retorna uma lista de arquivos de backup disponíveis, ordenados do mais novo para o mais antigo."""
        self._ensure_backup_dir_exists()
        try:
            backup_files = [
                (f, os.path.getmtime(os.path.join(self.backup_dir, f)))
                for f in os.listdir(self.backup_dir)
                if f.startswith("backup_") and f.endswith(".db")
            ]
            backup_files.sort(key=lambda x: x[1], reverse=True)
            return [file_name for file_name, _ in backup_files]
        except Exception as e:
            logging.error(f"Erro ao listar backups disponíveis: {e}")
            return []

    def restore_backup(self, backup_filename):
        """
        Restaura o banco de dados a partir de um arquivo de backup selecionado.
        É CRUCIAL que a aplicação seja reiniciada após esta operação.
        """
        backup_filepath = os.path.join(self.backup_dir, backup_filename)
        if not os.path.exists(backup_filepath):
            raise FileNotFoundError(f"Arquivo de backup não encontrado: {backup_filepath}")

        try:
            # Renomeia o banco de dados atual para criar uma cópia de segurança
            db_old_path = self.db_path + ".old"
            if os.path.exists(db_old_path):
                os.remove(db_old_path)
            if os.path.exists(self.db_path):
                os.rename(self.db_path, db_old_path)
            
            # Copia o arquivo de backup para o local do banco de dados original
            shutil.copy2(backup_filepath, self.db_path)
            logging.info(f"Banco de dados restaurado com sucesso a partir de: {backup_filename}")
        except Exception as e:
            # Tenta reverter a operação em caso de falha
            if not os.path.exists(self.db_path) and os.path.exists(db_old_path):
                os.rename(db_old_path, self.db_path)
            logging.error(f"Falha ao restaurar o backup: {e}")
            raise BackupError(f"Erro ao restaurar o backup: {e}", original_exception=e)

    def schedule_automatic_backup(self):
        """Agenda backups automáticos para ocorrerem diariamente às 02:00."""
        schedule.every().day.at("02:00").do(self._create_automatic_backup)
        logging.info("Backup automático agendado para as 02:00 diariamente.")
        while True:
            schedule.run_pending()
            time.sleep(60)

    def _update_last_backup_timestamp(self):
        """Atualiza o arquivo que armazena o timestamp do último backup."""
        self._ensure_backup_dir_exists()
        try:
            with open(self.last_backup_file, 'w') as f:
                f.write(datetime.now().isoformat())
            logging.info("Timestamp do último backup atualizado.")
        except IOError as e:
            logging.error(f"Não foi possível atualizar o timestamp do último backup: {e}")
