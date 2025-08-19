# -*- coding: utf-8 -*-

"""
Módulo da View de Acompanhamentos

Esta view permite ao usuário selecionar uma família e visualizar, adicionar,
editar ou excluir os registros de acompanhamento associados a ela.
"""

import logging
from datetime import datetime
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QGroupBox, QSplitter, QPushButton, QMessageBox, QLineEdit
)
from PySide6.QtGui import QFont
from app.utils.config_manager import ConfigManager
from app.core.database import DatabaseManager
from app.utils.signal_manager import SignalManager
from .follow_up_dialog import FollowUpDialog

class FollowUpView(QWidget):
    """
    Widget que representa a tela de Acompanhamentos.
    """
    def __init__(self, config: ConfigManager, parent=None):
        super().__init__(parent)
        self.config = config
        self.db_manager = DatabaseManager()
        self.current_family_id = None
        
        self.setup_ui()
        self.apply_styles()
        self.connect_signals()
        self.load_families_to_table()
        
        # --- CORREÇÃO: Conectado ao sinal global para atualizações ---
        SignalManager().data_synced.connect(self.load_families_to_table)
        SignalManager().theme_updated.connect(self.apply_styles)
        logging.info("FollowUpView inicializada.")

    def setup_ui(self):
        """ Configura os widgets e o layout da view em formato vertical. """
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(25, 25, 25, 25)
        main_layout.setSpacing(20)

        self.title_label = QLabel("Histórico de Acompanhamentos por Família")
        main_layout.addWidget(self.title_label)
        
        main_layout.addWidget(self.create_families_list_group())
        main_layout.addWidget(self.create_follow_ups_group())

    def create_families_list_group(self):
        """ Cria o grupo para listar e filtrar as famílias. """
        group = QGroupBox("Selecione uma Família")
        layout = QVBoxLayout(group)
        
        self.family_search_input = QLineEdit()
        self.family_search_input.setPlaceholderText("Buscar por nome do responsável...")
        layout.addWidget(self.family_search_input)
        
        self.families_table = QTableWidget(selectionBehavior=QTableWidget.SelectionBehavior.SelectRows, editTriggers=QTableWidget.EditTrigger.NoEditTriggers)
        self.families_table.setColumnCount(2)
        self.families_table.setHorizontalHeaderLabels(["ID", "Responsável"])
        self.families_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.families_table.setMaximumHeight(250)
        layout.addWidget(self.families_table)
        return group

    def create_follow_ups_group(self):
        """ Cria o grupo para exibir os acompanhamentos da família selecionada. """
        group = QGroupBox("Acompanhamentos Registrados")
        layout = QVBoxLayout(group)
        
        self.selected_family_label = QLabel("Nenhuma família selecionada")
        font = self.selected_family_label.font()
        font.setBold(True)
        self.selected_family_label.setFont(font)
        layout.addWidget(self.selected_family_label)
        
        buttons_layout = QHBoxLayout()
        self.add_button = QPushButton("Novo Acompanhamento")
        self.edit_button = QPushButton("Editar")
        self.delete_button = QPushButton("Excluir")
        buttons_layout.addWidget(self.add_button)
        buttons_layout.addWidget(self.edit_button)
        buttons_layout.addWidget(self.delete_button)
        buttons_layout.addStretch()
        layout.addLayout(buttons_layout)
        
        self.follow_ups_table = QTableWidget()
        # --- ALTERAÇÃO: Adicionada coluna 'Setor' ---
        self.follow_ups_table.setColumnCount(6)
        self.follow_ups_table.setHorizontalHeaderLabels(["ID", "Data", "Profissional", "Setor", "Status", "Descrição"])
        self.follow_ups_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.follow_ups_table.setColumnWidth(5, 300) # Ajuste do índice da coluna de descrição
        self.follow_ups_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.follow_ups_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.follow_ups_table)
        
        self.set_buttons_enabled(False)
        return group

    def apply_styles(self):
        """ Aplica os estilos dinâmicos que dependem do tema. """
        title_font = QFont(self.config.get_font_config('family'), int(self.config.get_font_config('size_large', 18)))
        title_font.setBold(True)
        self.title_label.setFont(title_font)
        self.title_label.setStyleSheet(f"color: {self.config.get_theme_color('primary_color')};")

    def connect_signals(self):
        """ Conecta os sinais dos widgets. """
        self.families_table.itemClicked.connect(self.on_family_selected)
        self.add_button.clicked.connect(self.add_follow_up)
        self.edit_button.clicked.connect(self.edit_follow_up)
        self.delete_button.clicked.connect(self.delete_follow_up)
        self.family_search_input.textChanged.connect(self.filter_families_table)

    def set_buttons_enabled(self, enabled):
        """ Habilita ou desabilita os botões de ação. """
        self.add_button.setEnabled(enabled)
        self.edit_button.setEnabled(enabled)
        self.delete_button.setEnabled(enabled)

    def load_families_to_table(self):
        """ Carrega a lista de famílias na tabela da esquerda. """
        selected_id = self.current_family_id
        self.families_table.setRowCount(0)
        families = self.db_manager.get_all_families()
        if not families: 
            self.selected_family_label.setText("Nenhuma família selecionada")
            self.follow_ups_table.setRowCount(0)
            self.set_buttons_enabled(False)
            return

        for row, family in enumerate(families):
            self.families_table.insertRow(row)
            self.families_table.setItem(row, 0, QTableWidgetItem(str(family['id'])))
            self.families_table.setItem(row, 1, QTableWidgetItem(family['responsible_name']))
            if family['id'] == selected_id:
                self.families_table.setCurrentCell(row, 0)
        
        if not selected_id:
            self.selected_family_label.setText("Nenhuma família selecionada")
            self.follow_ups_table.setRowCount(0)
            self.set_buttons_enabled(False)

    def on_family_selected(self, item):
        """ Chamado quando uma família é selecionada. """
        row = self.families_table.row(item)
        self.current_family_id = int(self.families_table.item(row, 0).text())
        family_name = self.families_table.item(row, 1).text()
        
        self.selected_family_label.setText(f"Acompanhamentos da Família de: {family_name}")
        self.set_buttons_enabled(True)
        self.load_follow_ups_to_table()

    def load_follow_ups_to_table(self):
        """ Carrega os acompanhamentos da família selecionada. """
        self.follow_ups_table.setRowCount(0)
        if not self.current_family_id: return
        
        follow_ups = self.db_manager.get_follow_ups_by_family_id(self.current_family_id)
        for row, record in enumerate(follow_ups):
            self.follow_ups_table.insertRow(row)
            
            date_obj = record['follow_up_date']
            date_str = date_obj.strftime('%d/%m/%Y') if date_obj else "Data inválida"

            self.follow_ups_table.setItem(row, 0, QTableWidgetItem(str(record['id'])))
            self.follow_ups_table.setItem(row, 1, QTableWidgetItem(date_str))
            self.follow_ups_table.setItem(row, 2, QTableWidgetItem(record['professional_name'] or ''))
            # --- ALTERAÇÃO: Adicionado valor da coluna 'Setor' ---
            self.follow_ups_table.setItem(row, 3, QTableWidgetItem(record.get('sector') or 'N/A'))
            self.follow_ups_table.setItem(row, 4, QTableWidgetItem(record['status'] or ''))
            self.follow_ups_table.setItem(row, 5, QTableWidgetItem(record['description'] or ''))

    def add_follow_up(self):
        """ Abre o diálogo para adicionar um novo acompanhamento. """
        if not self.current_family_id: return
        dialog = FollowUpDialog(family_id=self.current_family_id, parent=self)
        if dialog.exec():
            self.load_follow_ups_to_table() # Atualiza a tabela após a adição

    def edit_follow_up(self):
        """ Abre o diálogo para editar um acompanhamento selecionado. """
        selected_items = self.follow_ups_table.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Seleção Necessária", "Por favor, selecione um acompanhamento na tabela para editar.")
            return
            
        row = self.follow_ups_table.row(selected_items[0])
        record_id = int(self.follow_ups_table.item(row, 0).text())
        
        dialog = FollowUpDialog(family_id=self.current_family_id, follow_up_id=record_id, parent=self)
        if dialog.exec():
            self.load_follow_ups_to_table() # Atualiza a tabela após a edição

    def delete_follow_up(self):
        """ Exclui o acompanhamento selecionado. """
        selected_items = self.follow_ups_table.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Seleção Necessária", "Selecione um acompanhamento para excluir.")
            return

        row = self.follow_ups_table.row(selected_items[0])
        record_id = int(self.follow_ups_table.item(row, 0).text())
        
        reply = QMessageBox.question(self, "Confirmação",
                                     "Tem certeza que deseja excluir este registro de acompanhamento?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.db_manager.delete_follow_up(record_id)
            QMessageBox.information(self, "Sucesso", "Acompanhamento excluído com sucesso.")
            self.load_follow_ups_to_table()

    def filter_families_table(self):
        """ Filtra a tabela de famílias com base no texto de busca. """
        search_text = self.family_search_input.text().lower()
        for row in range(self.families_table.rowCount()):
            responsible_name_item = self.families_table.item(row, 1)
            
            if responsible_name_item:
                match = search_text in responsible_name_item.text().lower()
                self.families_table.setRowHidden(row, not match)
