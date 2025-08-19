# -*- coding: utf-8 -*-

"""
Módulo da View de Busca

Esta tela fornece uma interface de busca centralizada e permite a importação
de bancos de dados externos para consulta persistente.
"""

import logging
import os
import sys
import shutil # Módulo para copiar arquivos
from PySide6.QtCore import Qt, QStandardPaths
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QGroupBox,
    QSplitter, QMessageBox, QComboBox, QFileDialog
)
from PySide6.QtGui import QFont
from app.utils.config_manager import ConfigManager
from app.core.database import DatabaseManager
from app.core.external_db_manager import ExternalDBManager

def resource_path(relative_path):
    """ 
    Obtém o caminho absoluto para o recurso, funciona para dev e para PyInstaller.
    """
    try:
        # PyInstaller cria uma pasta temporária e armazena o caminho em sys._MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        # Se não estiver empacotado, o base_path é o diretório do script atual
        base_path = os.path.dirname(os.path.abspath(sys.argv[0] if hasattr(sys, 'frozen') else __file__))

    return os.path.join(base_path, relative_path)

class SearchView(QWidget):
    """
    Widget que representa a tela de Busca.
    """
    def __init__(self, config: ConfigManager, parent=None):
        super().__init__(parent)
        self.config = config
        self.db_manager = DatabaseManager()
        
        # --- CORREÇÃO APLICADA AQUI ---
        # Define o diretório de dados do usuário como um atributo da classe
        app_data_path = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
        self.external_data_dir = os.path.join(app_data_path, "external_data")
        
        self.setup_ui()
        self.apply_styles()
        self.connect_signals()
        self.populate_external_db_combo()
        logging.info("SearchView inicializada.")

    def setup_ui(self):
        """ Configura a interface da view. """
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(25, 25, 25, 25)
        main_layout.setSpacing(20)

        title_label = QLabel("Busca Avançada")
        title_font = QFont(self.config.get_font_config('family'), int(self.config.get_font_config('size_large', 18)))
        title_font.setBold(True)
        main_layout.addWidget(title_label)
        
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(self.create_internal_search_group())
        splitter.addWidget(self.create_external_search_group())
        main_layout.addWidget(splitter)

    def create_internal_search_group(self):
        """ Cria o painel para busca no banco de dados do sistema. """
        group = QGroupBox("Busca no Sistema (SGS)")
        layout = QVBoxLayout(group)

        search_layout = QHBoxLayout()
        self.internal_search_input = QLineEdit()
        self.internal_search_input.setPlaceholderText("Digite o nome, CPF ou NIS da pessoa...")
        self.internal_search_button = QPushButton("Buscar no Sistema")
        search_layout.addWidget(self.internal_search_input)
        search_layout.addWidget(self.internal_search_button)
        layout.addLayout(search_layout)

        self.internal_results_table = QTableWidget()
        self.internal_results_table.setColumnCount(6)
        self.internal_results_table.setHorizontalHeaderLabels([
            "Nome Encontrado", "CPF", "Parentesco", 
            "Responsável da Família", "Status Família", "ID Família"
        ])
        self.internal_results_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.internal_results_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.internal_results_table)
        return group

    def create_external_search_group(self):
        """ Cria o painel para busca em arquivos de banco de dados externos. """
        group = QGroupBox("Busca em Arquivos Externos")
        layout = QVBoxLayout(group)

        import_layout = QHBoxLayout()
        import_layout.addWidget(QLabel("Arquivos de dados importados:"))
        self.import_button = QPushButton("Importar Novo Arquivo...")
        import_layout.addStretch()
        import_layout.addWidget(self.import_button)
        layout.addLayout(import_layout)

        self.external_db_combo = QComboBox()
        layout.addWidget(self.external_db_combo)
        
        search_layout = QHBoxLayout()
        self.external_search_input = QLineEdit()
        self.external_search_input.setPlaceholderText("Digite o nome, CPF ou NIS para buscar no arquivo selecionado...")
        self.external_search_button = QPushButton("Buscar no Arquivo Selecionado")
        search_layout.addWidget(self.external_search_input)
        search_layout.addWidget(self.external_search_button)
        layout.addLayout(search_layout)

        self.external_results_table = QTableWidget()
        self.external_results_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.external_results_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.external_results_table)
        return group

    def apply_styles(self):
        """ Aplica estilos personalizados. """
        primary_color = self.config.get_theme_color('primary_color')
        text_light = self.config.get_theme_color('text_color_light')
        self.internal_search_button.setStyleSheet(f"background-color: {primary_color}; color: {text_light}; padding: 8px; border-radius: 5px;")
        self.external_search_button.setStyleSheet(f"background-color: {primary_color}; color: {text_light}; padding: 8px; border-radius: 5px;")
        self.import_button.setStyleSheet("padding: 8px;")

    def connect_signals(self):
        """ Conecta os sinais dos widgets. """
        self.internal_search_button.clicked.connect(self.perform_internal_search)
        self.internal_search_input.returnPressed.connect(self.perform_internal_search)
        self.external_search_button.clicked.connect(self.perform_external_search)
        self.external_search_input.returnPressed.connect(self.perform_external_search)
        self.import_button.clicked.connect(self.import_external_db)

    def populate_external_db_combo(self):
        """
        Verifica a pasta de dados do usuário e popula o ComboBox com os arquivos .db.
        """
        self.external_db_combo.clear()
        
        if not os.path.exists(self.external_data_dir):
            os.makedirs(self.external_data_dir)
            logging.info(f"Diretório de dados externos '{self.external_data_dir}' criado.")
        
        db_files = [f for f in os.listdir(self.external_data_dir) if f.endswith(('.db', '.sqlite', '.sqlite3'))]
        
        if not db_files:
            self.external_db_combo.addItem("Nenhum arquivo importado")
            self.external_db_combo.setEnabled(False)
        else:
            self.external_db_combo.addItems(db_files)
            self.external_db_combo.setEnabled(True)

    def import_external_db(self):
        """
        Abre um diálogo para o usuário selecionar um arquivo .db e o copia
        para a pasta de dados da aplicação.
        """
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar Banco de Dados Externo",
            "",
            "Bancos de Dados (*.db *.sqlite *.sqlite3);;Todos os Arquivos (*)"
        )

        if not file_path:
            return

        file_name = os.path.basename(file_path)
        dest_path = os.path.join(self.external_data_dir, file_name)

        if os.path.exists(dest_path):
            reply = QMessageBox.question(
                self, 
                "Arquivo Existente", 
                f"O arquivo '{file_name}' já existe. Deseja substituí-lo?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.No:
                return

        try:
            shutil.copy(file_path, dest_path)
            QMessageBox.information(self, "Sucesso", f"Arquivo '{file_name}' importado com sucesso!")
            self.populate_external_db_combo()
        except Exception as e:
            QMessageBox.critical(self, "Erro de Importação", f"Não foi possível importar o arquivo:\n{e}")
            logging.error(f"Erro ao copiar arquivo de '{file_path}' para '{dest_path}': {e}")

    def perform_internal_search(self):
        """ Executa a busca no banco de dados interno. """
        search_term = self.internal_search_input.text().strip()
        if not search_term:
            QMessageBox.warning(self, "Busca vazia", "Por favor, digite um termo para buscar.")
            return

        results = self.db_manager.search_all_people(search_term)
        self.internal_results_table.setRowCount(0)

        if not results:
            QMessageBox.information(self, "Nenhum resultado", "Nenhuma pessoa encontrada no sistema com o critério informado.")
            return

        for row, person_data in enumerate(results):
            self.internal_results_table.insertRow(row)
            self.internal_results_table.setItem(row, 0, QTableWidgetItem(person_data.get('person_name', '')))
            self.internal_results_table.setItem(row, 1, QTableWidgetItem(person_data.get('person_cpf', '')))
            self.internal_results_table.setItem(row, 2, QTableWidgetItem(person_data.get('kinship', '')))
            self.internal_results_table.setItem(row, 3, QTableWidgetItem(person_data.get('responsible_name', '')))
            self.internal_results_table.setItem(row, 4, QTableWidgetItem(person_data.get('family_status', '')))
            self.internal_results_table.setItem(row, 5, QTableWidgetItem(str(person_data.get('family_id', ''))))

    def perform_external_search(self):
        """ 
        Executa a busca no arquivo de banco de dados externo SELECIONADO.
        """
        selected_file = self.external_db_combo.currentText()
        if not selected_file or "Nenhum arquivo" in selected_file:
            QMessageBox.warning(self, "Nenhum Arquivo", "Nenhum arquivo de banco de dados foi importado ou selecionado para a busca.")
            return
            
        search_term = self.external_search_input.text().strip()
        if not search_term:
            QMessageBox.warning(self, "Busca vazia", "Por favor, digite um termo para buscar no arquivo.")
            return

        external_db_path = os.path.join(self.external_data_dir, selected_file)
        ext_manager = ExternalDBManager(external_db_path)
        results = ext_manager.search(search_term)

        self.external_results_table.setRowCount(0)
        self.external_results_table.setColumnCount(0)

        if results is None:
            QMessageBox.critical(self, "Erro", "Ocorreu um erro ao ler o arquivo de banco de dados. Verifique os logs.")
        elif not results:
            QMessageBox.information(self, "Nenhum resultado", "Nenhum registro encontrado no arquivo com o critério informado.")
        else:
            headers = list(results[0].keys())
            self.external_results_table.setColumnCount(len(headers))
            self.external_results_table.setHorizontalHeaderLabels(headers)
            
            for row_idx, row_data in enumerate(results):
                self.external_results_table.insertRow(row_idx)
                for col_idx, header in enumerate(headers):
                    cell_value = str(row_data.get(header, ''))
                    self.external_results_table.setItem(row_idx, col_idx, QTableWidgetItem(cell_value))

