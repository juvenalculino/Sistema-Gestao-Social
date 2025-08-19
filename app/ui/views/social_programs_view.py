# -*- coding: utf-8 -*-

"""
Módulo da View de Programas Sociais (Simplificado)
A lógica de sincronização foi removida desta camada.
"""
import logging
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QGroupBox, QSplitter, QPushButton, QMessageBox, QListWidget,
    QListWidgetItem, QAbstractItemView, QLineEdit
)
from PySide6.QtGui import QFont
from app.utils.config_manager import ConfigManager
from app.core.database import DatabaseManager
from app.utils.signal_manager import SignalManager
from .associate_program_dialog import AssociateProgramDialog
from .program_management_dialog import ProgramManagementDialog
from .family_program_management_dialog import FamilyProgramManagementDialog
from app.ui.widgets.custom_widgets import PrimaryButton, DangerButton

class SocialProgramsView(QWidget):
    """
    Widget que representa a tela de Gestão de Programas Sociais.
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
        self.load_programs_to_table()
        
        SignalManager().data_synced.connect(self.load_families_to_table)
        SignalManager().data_synced.connect(self.load_programs_to_table)
        SignalManager().theme_updated.connect(self.apply_styles)
        logging.info("SocialProgramsView inicializada.")
        
    def setup_ui(self):
        """ Configura a interface da view com layout vertical. """
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(25, 25, 25, 25)
        main_layout.setSpacing(20)

        self.title_label = QLabel("Gestão de Programas Sociais")
        main_layout.addWidget(self.title_label)

        main_splitter = QSplitter(Qt.Orientation.Vertical)
        main_splitter.addWidget(self.create_families_list_group())
        main_splitter.addWidget(self.create_master_programs_group())
        main_splitter.addWidget(self.create_associated_programs_group())
        
        main_splitter.setSizes([200, 200, 300])
        main_layout.addWidget(main_splitter)

    def create_families_list_group(self):
        """ Cria o grupo para listar e filtrar as famílias (Painel 1). """
        group = QGroupBox("1. Selecione uma Família")
        layout = QVBoxLayout(group)
        
        self.family_search_input = QLineEdit()
        self.family_search_input.setPlaceholderText("Buscar por nome do responsável...")
        layout.addWidget(self.family_search_input)
        
        self.families_table = QTableWidget(selectionBehavior=QTableWidget.SelectionBehavior.SelectRows, editTriggers=QTableWidget.EditTrigger.NoEditTriggers)
        self.families_table.setColumnCount(2)
        self.families_table.setHorizontalHeaderLabels(["ID", "Responsável"])
        self.families_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.families_table)
        return group

    def create_master_programs_group(self):
        """ Cria o grupo para gerenciar a lista geral de programas (Painel 2). """
        group = QGroupBox("Programas Sociais Disponíveis no Sistema")
        layout = QVBoxLayout(group)
        
        buttons_layout = QHBoxLayout()
        self.add_program_button = PrimaryButton("Adicionar Novo")
        self.edit_program_button = QPushButton("Editar Selecionado")
        self.delete_program_button = DangerButton("Excluir Selecionado")
        buttons_layout.addWidget(self.add_program_button)
        buttons_layout.addWidget(self.edit_program_button)
        buttons_layout.addWidget(self.delete_program_button)
        buttons_layout.addStretch()
        layout.addLayout(buttons_layout)
        
        self.master_programs_list = QListWidget()
        self.master_programs_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        layout.addWidget(self.master_programs_list)
        
        return group

    def create_associated_programs_group(self):
        """ Cria o grupo para gerenciar os programas associados (Painel 3). """
        group = QGroupBox("Programas Associados à Família Selecionada")
        layout = QVBoxLayout(group)
        
        self.selected_family_label = QLabel("Nenhuma família selecionada")
        font = self.selected_family_label.font()
        font.setBold(True)
        self.selected_family_label.setFont(font)
        layout.addWidget(self.selected_family_label)
        
        self.manage_programs_button = PrimaryButton("Gerenciar Programas da Família")
        layout.addWidget(self.manage_programs_button, alignment=Qt.AlignmentFlag.AlignLeft)
        
        self.associated_table = QTableWidget(selectionBehavior=QTableWidget.SelectionBehavior.SelectRows, editTriggers=QTableWidget.EditTrigger.NoEditTriggers)
        self.associated_table.setColumnCount(3)
        self.associated_table.setHorizontalHeaderLabels(["Nome do Programa", "Detalhes do Benefício", "Data"])
        self.associated_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.associated_table)
        
        self.manage_programs_button.setEnabled(False)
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
        self.manage_programs_button.clicked.connect(self.open_manage_family_programs_dialog)
        self.add_program_button.clicked.connect(self.add_program)
        self.edit_program_button.clicked.connect(self.edit_program)
        self.delete_program_button.clicked.connect(self.delete_program)
        self.family_search_input.textChanged.connect(self.filter_families_table)

    def load_families_to_table(self):
        """ Carrega a lista de famílias. """
        self.families_table.setRowCount(0)
        families = self.db_manager.get_all_families()
        for row, family in enumerate(families):
            self.families_table.insertRow(row)
            self.families_table.setItem(row, 0, QTableWidgetItem(str(family['id'])))
            self.families_table.setItem(row, 1, QTableWidgetItem(family['responsible_name']))

    def load_programs_to_table(self):
        """ Carrega a lista mestre de programas sociais na lista de gerenciamento. """
        self.master_programs_list.clear()
        programs = self.db_manager.get_all_social_programs()
        for program in programs:
            item = QListWidgetItem(f"{program['name']}")
            item.setToolTip(program['description'])
            item.setData(Qt.ItemDataRole.UserRole, program['id'])
            self.master_programs_list.addItem(item)

    def load_associated_programs_to_table(self):
        """ Carrega os programas associados à família selecionada. """
        self.associated_table.setRowCount(0)
        if not self.current_family_id: return
        
        associations = self.db_manager.get_family_associations(self.current_family_id)
        for row, assoc in enumerate(associations):
            self.associated_table.insertRow(row)
            self.associated_table.setItem(row, 0, QTableWidgetItem(assoc['program_name']))
            self.associated_table.setItem(row, 1, QTableWidgetItem(assoc['benefit_details']))
            self.associated_table.setItem(row, 2, QTableWidgetItem(assoc['start_date'].strftime('%d/%m/%Y')))

    def on_family_selected(self, item):
        """ Ações ao selecionar uma família. """
        row = self.families_table.row(item)
        self.current_family_id = int(self.families_table.item(row, 0).text())
        family_name = self.families_table.item(row, 1).text()
        
        self.selected_family_label.setText(f"Família de: {family_name}")
        self.manage_programs_button.setEnabled(True)
        self.load_associated_programs_to_table()

    def add_program(self):
        """ Abre o diálogo para adicionar um novo programa social. """
        dialog = ProgramManagementDialog(parent=self)
        dialog.exec()

    def edit_program(self):
        """ Abre o diálogo para editar um programa social selecionado. """
        selected_items = self.master_programs_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Seleção Necessária", "Selecione um programa para editar.")
            return
        
        program_id = selected_items[0].data(Qt.ItemDataRole.UserRole)
        dialog = ProgramManagementDialog(program_id=program_id, parent=self)
        if dialog.exec():
            if self.current_family_id: self.load_associated_programs_to_table()

    def delete_program(self):
        """ Exclui um programa social da lista mestre. """
        selected_items = self.master_programs_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Seleção Necessária", "Selecione um programa para excluir.")
            return
            
        program_id = selected_items[0].data(Qt.ItemDataRole.UserRole)
        program_name = selected_items[0].text()

        reply = QMessageBox.question(self, "Confirmação",
                                     f"Tem certeza que deseja excluir o programa '{program_name}' do sistema?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.db_manager.delete_social_program(program_id)
            QMessageBox.information(self, "Sucesso", "Programa excluído com sucesso.")
            # --- CORREÇÃO: Força a atualização imediata da lista ---
            self.load_programs_to_table()
            if self.current_family_id: self.load_associated_programs_to_table()

    def open_manage_family_programs_dialog(self):
        """ Abre o diálogo para gerenciar os programas da família. """
        if not self.current_family_id: return

        dialog = FamilyProgramManagementDialog(self.current_family_id, self)
        if dialog.exec():
            selected_ids = set(dialog.get_selected_program_ids())
            
            details = {}
            current_associations = self.db_manager.get_family_associations(self.current_family_id)
            current_ids = {assoc['program_id'] for assoc in current_associations}
            if not selected_ids.issubset(current_ids):
                details_dialog = AssociateProgramDialog(self)
                if not details_dialog.exec():
                    return
                details = details_dialog.get_details()
            
            self.db_manager.update_family_associations(self.current_family_id, selected_ids, details)
            self.load_associated_programs_to_table()

    def filter_families_table(self):
        """ Filtra a tabela de famílias com base no texto de busca. """
        search_text = self.family_search_input.text().lower()
        for row in range(self.families_table.rowCount()):
            responsible_name_item = self.families_table.item(row, 1)
            
            if responsible_name_item:
                match = search_text in responsible_name_item.text().lower()
                self.families_table.setRowHidden(row, not match)
