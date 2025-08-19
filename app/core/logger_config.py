# -*- coding: utf-8 -*-

"""
Módulo de Configuração de Logs

Configura o sistema de logging para registrar eventos importantes da aplicação.
"""

import logging
import sys
import os
from PySide6.QtCore import QStandardPaths
from app.utils.config_manager import ConfigManager
# --- CORREÇÃO APLICADA AQUI ---
# Importa a função do novo arquivo de utilitários.

def setup_logging(config: ConfigManager):
    """
    Configura o logger principal da aplicação.
    """
    log_file_name = config.get_logging_config('log_file', fallback='app_audit.log')
    log_level_str = config.get_logging_config('log_level', fallback='INFO')
    
    if not log_level_str:
        log_level_str = 'INFO'

    log_level = getattr(logging, log_level_str.upper(), logging.INFO)

    log_format = logging.Formatter(
        '%(asctime)s - [%(levelname)s] - %(name)s - (%(filename)s:%(lineno)d) - %(message)s'
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    if root_logger.hasHandlers():
        root_logger.handlers.clear()

    app_data_path = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    if not os.path.exists(app_data_path):
        os.makedirs(app_data_path, exist_ok=True)
    
    log_file_path = os.path.join(app_data_path, log_file_name)

    if log_file_path:
        file_handler = logging.FileHandler(log_file_path, encoding='utf-8')
        file_handler.setFormatter(log_format)
        root_logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(log_format)
    root_logger.addHandler(stream_handler)

    logging.info("Sistema de logs configurado com sucesso.")
    logging.info(f"Nível de log definido como: {log_level_str}")
    logging.info(f"Arquivo de log salvo em: {log_file_path}")
