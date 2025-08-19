# -*- coding: utf-8 -*-

"""
Módulo da View do Cadastro Único (CadÚnico) - Com Validações Aprimoradas
"""

import logging
from datetime import datetime
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QFormLayout,
    QDateEdit, QMessageBox, QGroupBox, QTextEdit
)
from PySide6.QtGui import QFont
from app.utils.config_manager import ConfigManager
from app.core.database import DatabaseManager
from app.core.validator import validate_cpf, clean_number, validate_nis_format
from app.utils.helpers import calculate_age
from app.utils.signal_manager import SignalManager
from app.ui.widgets.custom_widgets import SuccessButton, DangerButton
from app.utils.icon_manager import IconManager

class CadUnicoView(QWidget):
    """
    Widget que representa a tela de Gestão do Cadastro Único.
    """
    def __init__(self, config: ConfigManager, parent=None):
        super().__init__(parent)
        self.config = config
        self.db_manager = DatabaseManager()
        self.icon_manager = IconManager()
        self.current_individual_id = None
        self.setup_ui()
        self.apply_styles()
        self.connect_signals()
        self.load_individuals_to_table()
        
        SignalManager().theme_updated.connect(self.apply_styles)
        SignalManager().data_synced.connect(self.load_individuals_to_table)
        logging.info("CadUnicoView inicializada.")

    def setup_ui(self):
        """ Configura os widgets e o layout da view. """
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(25, 25, 25, 25)
        main_layout.setSpacing(20)

        self.title_label = QLabel("Gestão do Cadastro Único")
        main_layout.addWidget(self.title_label)
        
        panels_layout = QHBoxLayout()
        form_panel = self.create_form_group()
        form_panel.setFixedWidth(450)
        
        table_panel = QWidget()
        table_layout = QVBoxLayout(table_panel)
        table_layout.addWidget(self.create_filter_group())
        table_layout.addWidget(self.create_individuals_table())

        panels_layout.addWidget(form_panel)
        panels_layout.addWidget(table_panel)
        main_layout.addLayout(panels_layout)

    def create_form_group(self):
        """ Cria o grupo de formulário para cadastro e edição. """
        form_group = QGroupBox("Dados do Indivíduo")
        layout = QFormLayout(form_group)
        layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        
        self.name_input = QLineEdit()
        self.nis_input = QLineEdit()
        self.cpf_input = QLineEdit()
        self.cpf_input.setInputMask("000.000.000-00")
        self.dob_input = QDateEdit(calendarPopup=True)
        self.dob_input.setDisplayFormat("dd/MM/yyyy")
        self.dob_input.setDate(datetime.now().date())
        self.address_input = QLineEdit()
        self.reference_input = QLineEdit()
        self.observation_input = QTextEdit()
        self.observation_input.setFixedHeight(100)

        layout.addRow("Nome Completo:", self.name_input)
        layout.addRow("NIS:", self.nis_input)
        layout.addRow("CPF:", self.cpf_input)
        layout.addRow("Data de Nascimento:", self.dob_input)
        layout.addRow("Endereço:", self.address_input)
        layout.addRow("Ponto de Referência:", self.reference_input)
        layout.addRow("Observação:", self.observation_input)

        buttons_layout = QHBoxLayout()
        self.save_button = SuccessButton(" Salvar", self.icon_manager.get_icon("Salvar", "#FFFFFF"))
        self.clear_button = QPushButton(self.icon_manager.get_icon("Limpar", "#1F2937"), " Limpar")
        self.delete_button = DangerButton(" Excluir", self.icon_manager.get_icon("Excluir", "#FFFFFF"))
        
        button_min_width = 120
        self.save_button.setMinimumWidth(button_min_width)
        self.clear_button.setMinimumWidth(button_min_width)
        self.delete_button.setMinimumWidth(button_min_width)

        self.save_button.setIconSize(QSize(16, 16))
        self.clear_button.setIconSize(QSize(16, 16))
        self.delete_button.setIconSize(QSize(16, 16))
        self.delete_button.setEnabled(False)

        buttons_layout.addStretch()
        buttons_layout.addWidget(self.clear_button)
        buttons_layout.addWidget(self.delete_button)
        buttons_layout.addWidget(self.save_button)
        layout.addRow(buttons_layout)
        
        return form_group

    def create_filter_group(self):
        """ Cria o grupo de filtros e busca. """
        filter_group = QGroupBox("Busca e Filtros")
        layout = QHBoxLayout(filter_group)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Buscar por nome, CPF ou NIS...")
        layout.addWidget(self.search_input)
        return filter_group

    def create_individuals_table(self):
        """ Cria a tabela para listar os indivíduos. """
        self.individuals_table = QTableWidget()
        self.individuals_table.setColumnCount(6)
        self.individuals_table.setHorizontalHeaderLabels(["ID", "Nome", "CPF", "NIS", "Idade", "Endereço"])
        self.individuals_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.individuals_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.individuals_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        return self.individuals_table

    def apply_styles(self):
        """ Aplica os estilos dinâmicos que dependem do tema. """
        title_font = QFont(self.config.get_font_config('family'), int(self.config.get_font_config('size_large', 18)))
        title_font.setBold(True)
        self.title_label.setFont(title_font)
        self.title_label.setStyleSheet(f"color: {self.config.get_theme_color('primary_color')};")

    def connect_signals(self):
        """ Conecta os sinais dos widgets. """
        self.save_button.clicked.connect(self.save_individual)
        self.clear_button.clicked.connect(self.clear_form)
        self.delete_button.clicked.connect(self.delete_individual)
        self.individuals_table.itemClicked.connect(self.load_individual_to_form)
        self.search_input.textChanged.connect(self.filter_table)

    def _set_field_style(self, widget, valid=True):
        """Aplica um estilo de sucesso ou erro a um campo."""
        if valid:
            widget.setStyleSheet("")
        else:
            error_color = self.config.get_theme_color('error_color', '#EF4444')
            widget.setStyleSheet(f"border: 1px solid {error_color};")

    def _reset_field_styles(self):
        """Reseta o estilo de todos os campos do formulário."""
        self._set_field_style(self.name_input)
        self._set_field_style(self.cpf_input)
        self._set_field_style(self.nis_input)
        self._set_field_style(self.address_input)
        self._set_field_style(self.dob_input)

    def save_individual(self):
        """ Salva um novo indivíduo ou atualiza um existente com validações robustas. """
        self._reset_field_styles()
        
        name = self.name_input.text().strip()
        cpf = clean_number(self.cpf_input.text())
        nis = self.nis_input.text().strip()
        address = self.address_input.text().strip()
        dob = self.dob_input.date().toPython()

        # --- VALIDAÇÕES DE ENTRADA ---
        if len(name) < 3:
            QMessageBox.warning(self, "Nome Inválido", "O nome deve ter no mínimo 3 caracteres."); self._set_field_style(self.name_input, False); return
        if not cpf or not validate_cpf(cpf):
            QMessageBox.warning(self, "CPF Inválido", "O CPF é obrigatório e deve ser válido."); self._set_field_style(self.cpf_input, False); return
        if not address:
            QMessageBox.warning(self, "Campo Obrigatório", "O endereço é obrigatório."); self._set_field_style(self.address_input, False); return
        if dob >= datetime.now().date():
            QMessageBox.warning(self, "Data Inválida", "A data de nascimento não pode ser no futuro."); self._set_field_style(self.dob_input, False); return
        if calculate_age(dob) > 120:
            QMessageBox.warning(self, "Idade Inválida", "A idade não pode ser superior a 120 anos."); self._set_field_style(self.dob_input, False); return

        # --- VALIDAÇÕES DE DUPLICIDADE ---
        # CPF
        if self.db_manager.get_family_by_cpf(cpf) or self.db_manager.get_member_by_cpf(cpf):
            QMessageBox.warning(self, "CPF Duplicado", "Este CPF já está cadastrado em uma família (como responsável ou membro)."); self._set_field_style(self.cpf_input, False); return
        existing_cadunico_cpf = self.db_manager.get_cadunico_individual_by_cpf(cpf)
        if existing_cadunico_cpf and existing_cadunico_cpf['id'] != self.current_individual_id:
            QMessageBox.warning(self, "CPF Duplicado", f"Este CPF já pertence a '{existing_cadunico_cpf['name']}' no Cadastro Único."); self._set_field_style(self.cpf_input, False); return

        # NIS (se preenchido)
        if nis:
            if not validate_nis_format(nis):
                QMessageBox.warning(self, "NIS Inválido", "O NIS deve conter 11 dígitos numéricos."); self._set_field_style(self.nis_input, False); return
            if self.db_manager.get_family_by_nis(nis) or self.db_manager.get_member_by_nis(nis):
                QMessageBox.warning(self, "NIS Duplicado", "Este NIS já está cadastrado em uma família (como responsável ou membro)."); self._set_field_style(self.nis_input, False); return
            existing_cadunico_nis = self.db_manager.get_cadunico_individual_by_nis(nis) # Supondo que este método exista
            if existing_cadunico_nis and existing_cadunico_nis['id'] != self.current_individual_id:
                QMessageBox.warning(self, "NIS Duplicado", f"Este NIS já pertence a '{existing_cadunico_nis['name']}' no Cadastro Único."); self._set_field_style(self.nis_input, False); return

        individual_data = {
            'name': name, 'nis': nis, 'cpf': cpf, 'address': address,
            'dob': self.dob_input.date().toString("yyyy-MM-dd"),
            'reference': self.reference_input.text(),
            'observation': self.observation_input.toPlainText()
        }

        try:
            if self.current_individual_id:
                self.db_manager.update_cadunico_individual(self.current_individual_id, individual_data)
                QMessageBox.information(self, "Sucesso", "Dados atualizados com sucesso!")
            else:
                self.db_manager.add_cadunico_individual(individual_data)
                QMessageBox.information(self, "Sucesso", "Indivíduo cadastrado com sucesso!")
            
            self.clear_form()
        except Exception as e:
            logging.error(f"Erro ao salvar indivíduo do CadÚnico: {e}")
            QMessageBox.critical(self, "Erro de Banco de Dados", f"Não foi possível salvar os dados.\nErro: {e}")
        
    def clear_form(self):
        """ Limpa todos os campos do formulário. """
        self.current_individual_id = None
        self._reset_field_styles()
        self.name_input.clear()
        self.nis_input.clear()
        self.cpf_input.clear()
        self.dob_input.setDate(datetime.now().date())
        self.address_input.clear()
        self.reference_input.clear()
        self.observation_input.clear()
        self.delete_button.setEnabled(False)
        self.individuals_table.clearSelection()

    def delete_individual(self):
        """ Exclui o indivíduo selecionado. """
        if not self.current_individual_id: return
        reply = QMessageBox.question(self, "Confirmação",
                                     "Tem certeza que deseja excluir este registro?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.db_manager.delete_cadunico_individual(self.current_individual_id)
            QMessageBox.information(self, "Sucesso", "Registro excluído com sucesso.")
            self.clear_form()
            
    def load_individuals_to_table(self):
        """ Carrega os dados de todos os indivíduos na tabela. """
        self.individuals_table.setRowCount(0)
        individuals = self.db_manager.get_all_cadunico_individuals()
        if not individuals: return
        
        for row, person in enumerate(individuals):
            self.individuals_table.insertRow(row)
            age = calculate_age(person['dob'])
            self.individuals_table.setItem(row, 0, QTableWidgetItem(str(person['id'])))
            self.individuals_table.setItem(row, 1, QTableWidgetItem(person['name']))
            self.individuals_table.setItem(row, 2, QTableWidgetItem(person['cpf']))
            self.individuals_table.setItem(row, 3, QTableWidgetItem(person['nis']))
            self.individuals_table.setItem(row, 4, QTableWidgetItem(str(age)))
            self.individuals_table.setItem(row, 5, QTableWidgetItem(person['address'] or ''))

    def load_individual_to_form(self, item):
        """ Carrega os dados do indivíduo selecionado para o formulário. """
        row = self.individuals_table.row(item)
        individual_id = int(self.individuals_table.item(row, 0).text())
        
        person = self.db_manager.get_cadunico_individual_by_id(individual_id)
        if not person: return

        self.current_individual_id = individual_id
        self.name_input.setText(person['name'] or '')
        self.nis_input.setText(person['nis'] or '')
        self.cpf_input.setText(person['cpf'] or '')
        self.dob_input.setDate(person['dob'])
        self.address_input.setText(person['address'] or '')
        self.reference_input.setText(person['reference'] or '')
        self.observation_input.setText(person['observation'] or '')
        self.delete_button.setEnabled(True)

    def filter_table(self):
        """ Filtra a tabela em tempo real com base no texto de busca. """
        search_text = self.search_input.text().lower()
        for row in range(self.individuals_table.rowCount()):
            name_item = self.individuals_table.item(row, 1)
            cpf_item = self.individuals_table.item(row, 2)
            nis_item = self.individuals_table.item(row, 3)
            
            match = (
                search_text in name_item.text().lower() or
                search_text in cpf_item.text() or
                search_text in nis_item.text()
            )
            self.individuals_table.setRowHidden(row, not match)
