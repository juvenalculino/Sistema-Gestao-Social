# -*- coding: utf-8 -*-

"""
Módulo Principal da Aplicação

Este é o ponto de entrada da aplicação. Ele inicializa o QApplication,
configura o logging, o gerenciador de configurações, o serviço do Firebase,
e exibe a janela principal (MainWindow).
"""

import sys
import os
import logging
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QCoreApplication
from app.ui.main_window import MainWindow
from app.core.firebase_service import FirebaseSyncService
from app.utils.config_manager import ConfigManager
from app.core.logger_config import setup_logging
# Importa a função do novo arquivo de utilitários para quebrar a dependência circular.
from app.utils.path_utils import resource_path


class SocialManagementApp(QApplication):
    """
    Classe principal da aplicação que herda de QApplication.
    """
    def __init__(self, argv, config: ConfigManager):
        super().__init__(argv)
        
        self.config = config
        
        QCoreApplication.setOrganizationName("SGS")
        QCoreApplication.setApplicationName("Sistema de Gestão Social")

        self.load_stylesheet()
        # --- CORREÇÃO APLICADA AQUI ---
        # Resolve o caminho do service account key usando resource_path
        key_filename = self.config.get_firebase_config('service_account_key')
        key_path = resource_path(key_filename) if key_filename else None


        self.firebase_service = FirebaseSyncService(
            service_account_key_path=key_path,
            database_url=self.config.get_firebase_config('database_url')
        )
        
        
        self.firebase_service = FirebaseSyncService(
            service_account_key_path=self.config.get_firebase_config('service_account_key'),
            database_url=self.config.get_firebase_config('database_url')
        )
        
        self.firebase_service.initialize_and_connect()
        
        self.main_window = MainWindow(self.config)
        self.aboutToQuit.connect(self.cleanup)

    def load_stylesheet(self):
        """ Carrega a folha de estilos (QSS) da aplicação. """
        # Mantendo a lógica de carregar o caminho do config.ini para robustez
        style_path = "app/assets/styles/main_style.qss"
        
        if not style_path:
            logging.warning("Caminho da folha de estilos não encontrado no config.ini. Usando estilo padrão.")
            return

        absolute_style_path = resource_path(style_path)
        
        try:
            with open(absolute_style_path, "r", encoding="utf-8") as f:
                self.setStyleSheet(f.read())
            logging.info(f"Folha de estilos '{absolute_style_path}' carregada com sucesso.")
        except FileNotFoundError:
            logging.warning(f"Arquivo de estilo não encontrado em '{absolute_style_path}'. Usando estilo padrão.")
        except Exception as e:
            logging.error(f"Erro ao carregar a folha de estilos: {e}")

    def cleanup(self):
        """
        Executa a limpeza antes de a aplicação fechar, como parar o serviço
        do Firebase.
        """
        logging.info("Aplicação está fechando. Realizando limpeza...")
        self.firebase_service.stop()
        logging.info("Limpeza concluída.")

def main():
    """ Função principal que inicia a aplicação. """
    # --- CORREÇÃO APLICADA AQUI ---
    # 1. Inicializa o ConfigManager com o caminho seguro.
    config = ConfigManager(resource_path('config.ini'))

    # 2. Configura os logs, passando a instância do config para a função.
    setup_logging(config)
    
    # 3. Cria e executa a aplicação, passando o config já pronto.
    app = SocialManagementApp(sys.argv, config)
    app.main_window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
