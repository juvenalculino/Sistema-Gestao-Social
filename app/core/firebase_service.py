# -*- coding: utf-8 -*-

"""
Módulo de Serviço do Firebase - Refatorado para Fila de Banco de Dados

Este módulo gerencia a conexão e a sincronização de dados, lendo as tarefas
pendentes da tabela 'sync_queue' do banco de dados local.
"""

import logging
import threading
import json
from datetime import datetime
import firebase_admin
from firebase_admin import credentials, db
from PySide6.QtCore import QObject, Signal
from app.utils.helpers import check_internet_connection

class FirebaseSyncService(QObject):
    """
    Serviço que processa uma fila de sincronização persistente do banco de dados.
    """
    _instance = None
    _lock = threading.Lock()

    connection_status_changed = Signal(bool, str)
    
    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            with cls._lock:
                if not cls._instance:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, service_account_key_path=None, database_url=None):
        if not hasattr(self, '_initialized'):
            super().__init__()
            self.service_account_key_path = service_account_key_path
            self.database_url = database_url
            self.is_connected = False
            self.sync_thread = None
            self.stop_event = threading.Event()
            self._initialized = True
            logging.info("FirebaseSyncService instanciado.")

    def initialize_and_connect(self):
        """Inicializa a conexão com o Firebase e inicia os listeners."""
        if self.service_account_key_path and self.database_url:
            try:
                # Evita reinicialização da app Firebase
                if not firebase_admin._apps:
                    cred = credentials.Certificate(self.service_account_key_path)
                    firebase_admin.initialize_app(cred, {'databaseURL': self.database_url})
                self.start_connection_listener()
                logging.info("Conexão com Firebase inicializada.")
            except Exception as e:
                self.is_connected = False
                self.connection_status_changed.emit(False, f"Erro de inicialização: {e}")
                logging.error(f"Falha ao inicializar o Firebase: {e}")
        else:
            logging.warning("Credenciais do Firebase não configuradas. O serviço não será iniciado.")

    def start_connection_listener(self):
        """Verifica a conexão inicial e inicia o monitoramento contínuo."""
        initial_status = check_internet_connection()
        self.is_connected = initial_status
        message = "Online" if self.is_connected else "Offline"
        self.connection_status_changed.emit(self.is_connected, message)
        logging.info(f"Status inicial da conexão: {message}")

        if self.is_connected:
            self.process_sync_queue()

        self.connection_thread = threading.Thread(target=self._monitor_connection, daemon=True)
        self.connection_thread.start()

    def _monitor_connection(self):
        """Verifica a conexão periodicamente e reage a mudanças."""
        while not self.stop_event.is_set():
            self.stop_event.wait(15)
            current_status = check_internet_connection()
            if current_status != self.is_connected:
                self.is_connected = current_status
                message = "Online" if self.is_connected else "Offline"
                self.connection_status_changed.emit(self.is_connected, message)
                logging.info(f"Status da conexão alterado para: {message}")
                
                if self.is_connected:
                    logging.info("Conexão reestabelecida. Verificando fila de sincronização...")
                    self.process_sync_queue()

    # --- INÍCIO DA CORREÇÃO ---
    def resend_connection_status(self):
        """
        Re-emite o sinal de status de conexão com o estado atual.
        Útil para garantir que novas UIs recebam o status mais recente ao serem inicializadas.
        """
        message = "Online" if self.is_connected else "Offline"
        logging.info(f"Reenviando status da conexão para a UI: {message}")
        self.connection_status_changed.emit(self.is_connected, message)
    # --- FIM DA CORREÇÃO ---

    def process_sync_queue(self):
        """Inicia o thread de sincronização se estiver online e não houver um rodando."""
        if self.is_connected and (self.sync_thread is None or not self.sync_thread.is_alive()):
            self.sync_thread = threading.Thread(target=self._sync_worker, daemon=True)
            self.sync_thread.start()
            logging.info("Thread de sincronização iniciado para processar a fila do banco de dados.")

    def _sync_worker(self):
        """
        Worker que busca itens da fila do DB e os envia para o Firebase.
        """
        from app.core.database import DatabaseManager  # Importação tardia para evitar importação circular
        db_manager = DatabaseManager()
        
        while not self.stop_event.is_set() and self.is_connected:
            pending_items = db_manager.get_pending_sync_items()
            if not pending_items:
                logging.info("Fila de sincronização do banco de dados vazia.")
                break # Sai do loop se não há mais itens

            for item in pending_items:
                if not self.is_connected:
                    logging.warning("Conexão perdida. Pausando sincronização.")
                    return # Para o worker se ficar offline

                try:
                    node = item['node']
                    record_id = item['record_id']
                    action = item['action']
                    path = f"{node}/{record_id}"

                    logging.info(f"Processando item da fila ID {item['id']}: {action} em {path}")

                    ref = db.reference(path)
                    
                    if action == 'SET':
                        data = json.loads(item['data_json'])
                        ref.set(data)
                    elif action == 'DELETE':
                        ref.delete()
                    
                    # Se a operação foi bem-sucedida, remove da fila local
                    db_manager.remove_from_sync_queue(item['id'])
                    logging.info(f"Item ID {item['id']} sincronizado e removido da fila com sucesso.")

                except Exception as e:
                    logging.error(f"Erro ao sincronizar item ID {item['id']}: {e}. O item permanecerá na fila.")
                    # Espera um pouco antes de tentar o próximo para não sobrecarregar em caso de erro persistente
                    self.stop_event.wait(5)
        
        logging.info("Worker de sincronização concluiu seu ciclo.")

    def stop(self):
        """Para os threads de monitoramento e sincronização de forma segura."""
        logging.info("Parando o FirebaseSyncService...")
        self.stop_event.set()
        if self.sync_thread and self.sync_thread.is_alive():
            self.sync_thread.join()
        if hasattr(self, 'connection_thread') and self.connection_thread.is_alive():
            self.connection_thread.join()
        logging.info("FirebaseSyncService parado.")
