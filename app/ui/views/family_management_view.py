# -*- coding: utf-8 -*-

"""
Módulo da View de Gestão de Famílias com Sincronização Híbrida (SQLite + Firebase)
"""

import logging
from datetime import datetime
from PySide6.QtCore import Qt, QSize, QObject, QRunnable, QThreadPool, Signal, Slot
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QFormLayout,
    QDateEdit, QComboBox, QMessageBox, QGroupBox, QSplitter, QPushButton, QApplication, QFileDialog
)
from PySide6.QtGui import QFont
from app.utils.config_manager import ConfigManager
from typing import List, Dict
from app.core.database import DatabaseManager
from app.core.report_generator import ReportGenerator
from app.core.validator import validate_cpf, clean_number, validate_age, validate_nis_format
from app.utils.helpers import calculate_age
from app.ui.views.family_members_dialog import FamilyMemberDialog
from app.utils.signal_manager import SignalManager
from app.ui.widgets.custom_widgets import SuccessButton, DangerButton, PrimaryButton
from app.utils.icon_manager import IconManager


# --- NOVA CLASSE WORKER PARA EXPORTAÇÃO ---
class ExcelExportWorker(QRunnable):
    """
    Worker que executa a exportação para Excel em uma thread separada para não bloquear a UI.
    """
    class WorkerSignals(QObject):
        finished = Signal(str)
        error = Signal(str)

    def __init__(self, db_manager, report_generator, file_path, family_id=None):
        super().__init__()
        self.db_manager = db_manager
        self.report_generator = report_generator
        self.file_path = file_path
        self.family_id = family_id
        self.signals = self.WorkerSignals()

    @Slot()
    def run(self):
        try:
            if self.family_id:
                # Exporta apenas uma família
                details = self.db_manager.get_full_family_details(self.family_id)
                data_to_export = [details] if details else []
            else:
                # Exporta todas as famílias
                data_to_export = self.db_manager.get_all_families_full_details()

            if not data_to_export:
                self.signals.error.emit("Nenhum dado encontrado para exportar.")
                return

            success = self.report_generator.export_families_to_excel(data_to_export, self.file_path)
            if success:
                self.signals.finished.emit(self.file_path)
            else:
                self.signals.error.emit("Ocorreu um erro inesperado durante a exportação.")
        except Exception as e:
            logging.error(f"Erro na thread de exportação: {e}")
            self.signals.error.emit(str(e))


class FamilyManagementView(QWidget):
    """
    Widget que representa a tela de Gestão de Famílias.
    """
    def __init__(self, config: ConfigManager, parent=None):
        super().__init__(parent)
        self.config = config
        self.db_manager = DatabaseManager()
        self.report_generator = ReportGenerator() # Adicionado
        self.icon_manager = IconManager()
        self.current_family_id = None
        self.thread_pool = QThreadPool() # Adicionado
        
        self.setup_ui()
        self.apply_styles()
        self.connect_signals()
        self.load_families_to_table()
        
        SignalManager().theme_updated.connect(self.apply_styles)
        SignalManager().data_synced.connect(self.load_families_to_table)
        
        logging.info("FamilyManagementView inicializada.")
        
    def setup_ui(self):
        """ Configura os widgets e o layout da view. """
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(25, 25, 25, 25)
        main_layout.setSpacing(20)

        self.title_label = QLabel("Gestão de Famílias e Membros")
        main_layout.addWidget(self.title_label)

        top_layout = QHBoxLayout()
        top_layout.addWidget(self.create_form_group(), stretch=2)
        top_layout.addWidget(self.create_filter_group(), stretch=1)
        main_layout.addLayout(top_layout)

        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(self.create_families_table_group())
        splitter.addWidget(self.create_members_table_group())
        splitter.setSizes([400, 200])
        main_layout.addWidget(splitter)

    def create_form_group(self):
        """ Cria o grupo de formulário para cadastro e edição. """
        form_group = QGroupBox("Dados da Família")
        layout = QFormLayout(form_group)
        layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        
        self.resp_name_input = QLineEdit()
        self.resp_cpf_input = QLineEdit()
        self.resp_cpf_input.setInputMask("000.000.000-00")
        self.resp_dob_input = QDateEdit(calendarPopup=True)
        self.resp_dob_input.setDisplayFormat("dd/MM/yyyy")
        self.resp_dob_input.setDate(datetime.now().date())
        
        self.resp_gender_input = QComboBox()
        self.resp_gender_input.addItems(["", "Masculino", "Feminino", "Outro", "Não Informar"])
        
        self.resp_nis_input = QLineEdit()
        # NOVO CAMPO: Renda per capita
        self.income_input = QLineEdit()
        self.income_input.setPlaceholderText("Renda per capta (R$)")
        self.address_input = QLineEdit()
        
        self.reference_input = QLineEdit()
        self.phone_input = QLineEdit()
        self.phone_input.setInputMask("(00) 00000-0000")
        self.status_input = QComboBox()
        self.status_input.addItems(["Normal", "Em Acompanhamento", "Concluído", "Pendente", "Cancelado"])

        layout.addRow("Nome do Responsável:", self.resp_name_input)
        layout.addRow("CPF do Responsável:", self.resp_cpf_input)
        layout.addRow("Data de Nasc.:", self.resp_dob_input)
        layout.addRow("Gênero:", self.resp_gender_input)
        layout.addRow("NIS do Responsável:", self.resp_nis_input)
        layout.addRow("Endereço:", self.address_input)
        layout.addRow("Renda (R$):", self.income_input)  # NOVA LINHA
        layout.addRow("Ponto de Referência:", self.reference_input)
        layout.addRow("Telefone:", self.phone_input)
        layout.addRow("Status do Acompanhamento:", self.status_input)

        buttons_layout = QHBoxLayout()
        self.save_button = SuccessButton("Salvar Família")
        self.clear_button = QPushButton("Limpar")
        self.delete_button = DangerButton("Excluir Família")
        
        # --- NOVO BOTÃO DE EXPORTAÇÃO ---
        self.export_button = QPushButton("TO .XLSX")
        self.export_button.setIcon(self.icon_manager.get_icon("Exportar"))
        
        self.save_button.setIcon(self.icon_manager.get_icon("Salvar", "#FFFFFF"))
        self.clear_button.setIcon(self.icon_manager.get_icon("Limpar", "#1F2937"))
        self.delete_button.setIcon(self.icon_manager.get_icon("Excluir", "#FFFFFF"))
        
        button_min_width = 150
        self.save_button.setMinimumWidth(button_min_width)
        self.clear_button.setMinimumWidth(button_min_width)
        self.delete_button.setMinimumWidth(button_min_width)
        self.export_button.setMinimumWidth(button_min_width)

        self.save_button.setIconSize(QSize(16, 16))
        self.clear_button.setIconSize(QSize(16, 16))
        self.export_button.setIconSize(QSize(16, 16))
        self.delete_button.setIconSize(QSize(16, 16))
        self.delete_button.setEnabled(False)

        buttons_layout.addStretch()
        buttons_layout.addWidget(self.clear_button)
        buttons_layout.addWidget(self.export_button) # Adicionado
        buttons_layout.addWidget(self.delete_button)
        buttons_layout.addWidget(self.save_button)
        layout.addRow(buttons_layout)
        
        return form_group

    def create_filter_group(self):
        """ Cria o grupo de filtros e busca. """
        filter_group = QGroupBox("Busca e Filtros de Famílias")
        layout = QVBoxLayout(filter_group)
        layout.addWidget(QLabel("Buscar por Nome ou CPF do Responsável:"))
        self.search_term_input = QLineEdit()
        self.search_term_input.setPlaceholderText("Digite para buscar...")
        layout.addWidget(self.search_term_input)
        
        layout.addWidget(QLabel("Filtrar por Status:"))
        self.status_filter_check = QComboBox()
        self.status_filter_check.addItems(["Todos", "Em Acompanhamento", "Normal", "Concluído", "Pendente", "Cancelado"])
        layout.addWidget(self.status_filter_check)
        
        layout.addWidget(QLabel("Contém Crianças na Primeira Infância (0-6 anos)?"))
        self.first_childhood_filter_check = QComboBox()
        self.first_childhood_filter_check.addItems(["Todos", "Sim", "Não"])
        layout.addWidget(self.first_childhood_filter_check)
        layout.addStretch()
        return filter_group

    def create_families_table_group(self):
        """ Cria o grupo contendo a tabela de famílias. """
        group = QGroupBox("Famílias Cadastradas")
        layout = QVBoxLayout(group)
        self.families_table = QTableWidget()
        self.families_table.setColumnCount(7)
        self.families_table.setHorizontalHeaderLabels([
            "ID", "Responsável", "CPF", "Nº Membros", "Idade (Resp.)", "Renda",  "Status", "Data Cadastro"
        ])
        self.families_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.families_table.verticalHeader().setVisible(False)
        self.families_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.families_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.families_table)
        return group

    def create_members_table_group(self):
        """ Cria o grupo contendo a tabela de membros e seus botões. """
        group = QGroupBox("Membros da Família Selecionada")
        layout = QVBoxLayout(group)
        
        members_button_layout = QHBoxLayout()
        self.add_member_button = PrimaryButton("Adicionar Membro")
        self.edit_member_button = QPushButton("Editar Membro")
        self.delete_member_button = DangerButton("Excluir Membro")
        
        self.add_member_button.setIcon(self.icon_manager.get_icon("Adicionar", "#FFFFFF"))
        self.edit_member_button.setIcon(self.icon_manager.get_icon("Editar", "#1F2937"))
        self.delete_member_button.setIcon(self.icon_manager.get_icon("Excluir", "#FFFFFF"))
        
        button_min_width = 160
        self.add_member_button.setMinimumWidth(button_min_width)
        self.edit_member_button.setMinimumWidth(button_min_width)
        self.delete_member_button.setMinimumWidth(button_min_width)
        
        self.add_member_button.setIconSize(QSize(16, 16))
        self.edit_member_button.setIconSize(QSize(16, 16))
        self.delete_member_button.setIconSize(QSize(16, 16))
        
        members_button_layout.addStretch()
        members_button_layout.addWidget(self.add_member_button)
        members_button_layout.addWidget(self.edit_member_button)
        members_button_layout.addWidget(self.delete_member_button)
        layout.addLayout(members_button_layout)

        self.members_table = QTableWidget()
        self.members_table.setColumnCount(7)
        self.members_table.setHorizontalHeaderLabels(["ID", "Nome", "CPF", "Parentesco", "Idade", "Status", "NIS"])
        self.members_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.members_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.members_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.members_table)
        
        self.add_member_button.setEnabled(False)
        self.edit_member_button.setEnabled(False)
        self.delete_member_button.setEnabled(False)
        
        return group

    def apply_styles(self):
        """
        Aplica os estilos dinâmicos que dependem da configuração do tema.
        """
        title_font = QFont(self.config.get_font_config('family'), int(self.config.get_font_config('size_large', 18)))
        title_font.setBold(True)
        self.title_label.setFont(title_font)
        self.title_label.setStyleSheet(f"color: {self.config.get_theme_color('primary_color')};")

    def connect_signals(self):
        """ Conecta os sinais dos widgets aos slots (métodos). """
        self.save_button.clicked.connect(self.save_family)
        self.clear_button.clicked.connect(self.clear_form)
        self.delete_button.clicked.connect(self.delete_family)
        self.export_button.clicked.connect(self.export_data_to_excel) # Adicionado
        self.families_table.itemClicked.connect(self.on_family_selected)
        
        # --- SINAIS DOS FILTROS CONECTADOS À NOVA FUNÇÃO ---
        self.search_term_input.textChanged.connect(self.filter_table)
        self.status_filter_check.currentIndexChanged.connect(self.filter_table)
        self.first_childhood_filter_check.currentIndexChanged.connect(self.filter_table)
        
        self.add_member_button.clicked.connect(self.open_add_member_dialog)
        self.edit_member_button.clicked.connect(self.open_edit_member_dialog)
        self.delete_member_button.clicked.connect(self.delete_member)
        self.members_table.itemSelectionChanged.connect(self.on_member_selected)

    def _set_field_style(self, widget, valid=True):
        """Aplica um estilo de sucesso ou erro a um campo."""
        if valid:
            widget.setStyleSheet("")
        else:
            error_color = self.config.get_theme_color('error_color', '#EF4444')
            widget.setStyleSheet(f"border: 1px solid {error_color};")

    def _reset_field_styles(self):
        """Reseta o estilo de todos os campos do formulário."""
        self._set_field_style(self.resp_name_input)
        self._set_field_style(self.resp_cpf_input)
        self._set_field_style(self.income_input)
        self._set_field_style(self.address_input)
        self._set_field_style(self.resp_dob_input)
        self._set_field_style(self.resp_nis_input)

    def save_family(self):
        """ Salva uma nova família ou atualiza uma existente com validações. """
        self._reset_field_styles()

        name = self.resp_name_input.text().strip()
        cpf = clean_number(self.resp_cpf_input.text())
        address = self.address_input.text().strip()
        dob = self.resp_dob_input.date().toPython()
        nis = self.resp_nis_input.text().strip()
        phone = self.phone_input.text()
        
        try:
            per_capita_income = float(self.income_input.text()) if self.income_input.text() else 0.0
        except ValueError:
            QMessageBox.warning(self, "Valor Inválido", "Digite um valor numérico válido para a renda per capita")
            self._set_field_style(self.income_input, False)
            return

        # --- VALIDAÇÕES DE ENTRADA ---
        if not name or len(name) < 9:
            QMessageBox.warning(self, "Nome Inválido", "O nome do responsável é obrigatório e deve ter no mínimo 9 caracteres."); self._set_field_style(self.resp_name_input, False); return
        if not cpf or not validate_cpf(cpf):
            QMessageBox.warning(self, "CPF Inválido", "O CPF do responsável é obrigatório e deve ser válido."); self._set_field_style(self.resp_cpf_input, False); return
        if not address:
            QMessageBox.warning(self, "Campo Obrigatório", "O endereço é obrigatório."); self._set_field_style(self.address_input, False); return
        
        # --- NOVAS VALIDAÇÕES ---
        if per_capita_income < 0:
            QMessageBox.warning(self, "Renda Inválida", "O valor da renda per capita não pode ser negativo."); self._set_field_style(self.income_input, False); return
        if dob > datetime.now().date():
            QMessageBox.warning(self, "Data de Nascimento Inválida", "A data de nascimento não pode ser no futuro."); self._set_field_style(self.resp_dob_input, False); return
        if len(clean_number(phone)) < 11:
            QMessageBox.warning(self, "Telefone Incompleto", "O número de telefone deve ser preenchido completamente."); self._set_field_style(self.phone_input, False); return
        # --- FIM DAS NOVAS VALIDAÇÕES ---

        existing_family = self.db_manager.get_family_by_cpf(cpf)
        if existing_family and (not self.current_family_id or existing_family['id'] != self.current_family_id):
            QMessageBox.warning(self, "CPF Duplicado", f"O CPF {cpf} já está cadastrado para o responsável '{existing_family['responsible_name']}'.")
            self._set_field_style(self.resp_cpf_input, False)
            return
                
        is_age_valid, age = validate_age(dob, min_age=16)
        if not is_age_valid:
            QMessageBox.warning(self, "Idade Inválida", f"O responsável deve ter no mínimo 16 anos. Idade calculada: {age} anos."); self._set_field_style(self.resp_dob_input, False); return
        
        if nis and not validate_nis_format(nis):
            QMessageBox.warning(self, "NIS Inválido", "O NIS deve conter 11 dígitos numéricos."); self._set_field_style(self.resp_nis_input, False); return
        
        # --- NOVA VALIDAÇÃO: VERIFICA SE O CPF JÁ É UM MEMBRO ---
        if not self.current_family_id: # Apenas ao criar uma nova família
            existing_member = self.db_manager.get_member_by_cpf(cpf)
            if existing_member:
                original_family = self.db_manager.get_family_by_id(existing_member['family_id'])
                original_resp_name = original_family['responsible_name'] if original_family else "Desconhecido"
                
                reply = QMessageBox.question(self, "Pessoa já cadastrada como Membro",
                    f"A pessoa com CPF {cpf} já está cadastrada como membro da família de '{original_resp_name}'.\n\n"
                    "Deseja removê-la da família anterior para cadastrá-la como responsável de uma nova família?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
                
                if reply == QMessageBox.StandardButton.Yes:
                    self.db_manager.delete_member(existing_member['id'])
                    logging.info(f"Membro com CPF {cpf} removido da família anterior para se tornar responsável.")
                else:
                    return # Aborta a operação se o usuário não confirmar
        # --- FIM DA NOVA VALIDAÇÃO ---


        family_data = {
            'responsible_name': name, 'responsible_cpf': cpf, 'per_capita_income': per_capita_income, 'address': address,
            'responsible_dob': self.resp_dob_input.date().toString("yyyy-MM-dd"),
            'gender': self.resp_gender_input.currentText(),
            'responsible_nis': nis,
            'reference': self.reference_input.text().strip(),
            'phone': self.phone_input.text(),
            'status': self.status_input.currentText()
        }

        try:
            if self.current_family_id:
                self.db_manager.update_family(self.current_family_id, family_data)
                QMessageBox.information(self, "Sucesso", "Família atualizada com sucesso!")
            else:
                self.db_manager.add_family(family_data)
                QMessageBox.information(self, "Sucesso", "Família cadastrada com sucesso!")
            
            self.clear_form()
        except Exception as e:
            logging.error(f"Erro ao salvar família: {e}")
            QMessageBox.critical(self, "Erro de Banco de Dados", f"Não foi possível salvar a família.\nErro: {e}")

    def clear_form(self):
        """ Limpa todos os campos do formulário e a seleção. """
        self.current_family_id = None
        self._reset_field_styles()
        self.resp_name_input.clear()
        self.resp_nis_input.clear()
        self.income_input.clear()
        self.address_input.clear()
        self.reference_input.clear()
        self.resp_cpf_input.clear()
        self.phone_input.clear()
        self.resp_dob_input.setDate(datetime.now().date())
        self.resp_gender_input.setCurrentIndex(0)
        self.status_input.setCurrentIndex(0)
        self.delete_button.setEnabled(False)
        self.add_member_button.setEnabled(False)
        self.families_table.clearSelection()
        self.members_table.setRowCount(0)

    def delete_family(self):
        """ Exclui a família selecionada. """
        if not self.current_family_id: return
        
        reply = QMessageBox.question(self, "Confirmação",
                                     "Tem certeza que deseja excluir esta família e todos os seus membros?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.db_manager.delete_family(self.current_family_id)
            QMessageBox.information(self, "Sucesso", "Família excluída com sucesso.")
            self.clear_form()
            # --- CORREÇÃO: Força a atualização imediata da tabela ---
            self.load_families_to_table()

    def load_families_to_table(self):
        """ Carrega os dados de todas as famílias na tabela. """
        current_selection = self.current_family_id
        self.families_table.setRowCount(0)
        families = self.db_manager.get_all_families()
        if not families: 
            self.members_table.setRowCount(0)
            return
        
        for row_num, family in enumerate(families):
            self.families_table.insertRow(row_num)
            
            created_at_datetime = family['created_at']
            created_at_display = created_at_datetime.strftime('%d/%m/%Y')

            dob = family['responsible_dob']
            age = calculate_age(dob)
            
            self.families_table.setItem(row_num, 0, QTableWidgetItem(str(family['id'])))
            self.families_table.setItem(row_num, 1, QTableWidgetItem(family['responsible_name']))
            self.families_table.setItem(row_num, 2, QTableWidgetItem(family['responsible_cpf']))
            self.families_table.setItem(row_num, 3, QTableWidgetItem(str(family['member_count'])))
            income = family.get('per_capita_income', 0.0)
            self.families_table.setItem(row_num, 5, QTableWidgetItem(f"R$ {income:.2f}"))
            self.families_table.setItem(row_num, 4, QTableWidgetItem(str(age)))
            self.families_table.setItem(row_num, 5, QTableWidgetItem(family['status']))
            self.families_table.setItem(row_num, 6, QTableWidgetItem(created_at_display))
            
            if family['id'] == current_selection:
                self.families_table.selectRow(row_num)
        
        self.load_members_to_table()

    def on_family_selected(self, item):
        """ Chamado quando uma família é selecionada na tabela. """
        selected_row = self.families_table.row(item)
        family_id = int(self.families_table.item(selected_row, 0).text())
        self.current_family_id = family_id
        
        self.load_family_to_form()
        self.load_members_to_table()
        self.add_member_button.setEnabled(True)

    def load_family_to_form(self):
        """ Carrega os dados da família selecionada para o formulário. """
        if not self.current_family_id: return
        family_data = self.db_manager.get_family_by_id(self.current_family_id)
        if not family_data: 
            self.clear_form()
            return

        self.resp_name_input.setText(family_data['responsible_name'] or "")
        self.resp_nis_input.setText(family_data['responsible_nis'] or "")
        per_capita_income = family_data.get('per_capita_income', 0.0)
        self.income_input.setText(str(per_capita_income) if per_capita_income else "")
        self.address_input.setText(family_data['address'] or "")
        self.reference_input.setText(family_data['reference'] or "")
        self.resp_cpf_input.setText(str(family_data['responsible_cpf'] or ""))
        self.phone_input.setText(str(family_data['phone'] or ""))
        self.resp_dob_input.setDate(family_data['responsible_dob'])
        self.resp_gender_input.setCurrentText(family_data['gender'] or "")
        
        index = self.status_input.findText(family_data['status'], Qt.MatchFlag.MatchFixedString)
        if index >= 0: self.status_input.setCurrentIndex(index)
        
        self.delete_button.setEnabled(True)
    
    def clear_form_and_selection(self):
        """Limpa o formulário e a seleção da tabela, ideal após uma busca."""
        self.current_family_id = None
        self.families_table.clearSelection()
        self.clear_form()

    def load_members_to_table(self):
        """ Carrega os membros da família selecionada para a tabela de membros. """
        self.members_table.setRowCount(0)
        self.edit_member_button.setEnabled(False)
        self.delete_member_button.setEnabled(False)
        if not self.current_family_id: return

        members = self.db_manager.get_members_by_family_id(self.current_family_id)
        if members:
            for row_num, member in enumerate(members):
                self.members_table.insertRow(row_num)
                age = calculate_age(member['dob'])
                self.members_table.setItem(row_num, 0, QTableWidgetItem(str(member['id'])))
                self.members_table.setItem(row_num, 1, QTableWidgetItem(member['name']))
                self.members_table.setItem(row_num, 2, QTableWidgetItem(member['cpf']))
                self.members_table.setItem(row_num, 3, QTableWidgetItem(member['kinship']))
                self.members_table.setItem(row_num, 4, QTableWidgetItem(str(age)))
                self.members_table.setItem(row_num, 5, QTableWidgetItem(member['status']))
                self.members_table.setItem(row_num, 6, QTableWidgetItem(member['nis'] or 'N/A'))
        
    def on_member_selected(self):
        """ Habilita os botões de edição/exclusão quando um membro é selecionado. """
        is_member_selected = bool(self.members_table.selectedItems())
        self.edit_member_button.setEnabled(is_member_selected)
        self.delete_member_button.setEnabled(is_member_selected)

    def open_add_member_dialog(self):
        """ Abre o diálogo para adicionar um novo membro. """
        if not self.current_family_id: return
        dialog = FamilyMemberDialog(family_id=self.current_family_id, parent=self)
        dialog.exec()

    def open_edit_member_dialog(self):
        """ Abre o diálogo para editar um membro selecionado. """
        selected_items = self.members_table.selectedItems()
        if not selected_items: return
        
        selected_row = self.members_table.row(selected_items[0])
        member_id = int(self.members_table.item(selected_row, 0).text())

        dialog = FamilyMemberDialog(family_id=self.current_family_id, member_id=member_id, parent=self)
        dialog.exec()

    def delete_member(self):
        """ Exclui o membro selecionado. """
        selected_items = self.members_table.selectedItems()
        if not selected_items: return
        
        selected_row = self.members_table.row(selected_items[0])
        member_id = int(self.members_table.item(selected_row, 0).text())
        member_name = self.members_table.item(selected_row, 1).text()

        reply = QMessageBox.question(self, "Confirmação",
                                     f"Tem certeza que deseja excluir o membro '{member_name}'?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.db_manager.delete_member(member_id)
            QMessageBox.information(self, "Sucesso", "Membro excluído com sucesso.")
    
    def filter_table(self):
        """
        Busca no banco de dados com base nos filtros e atualiza a tabela.
        """
        search_term = self.search_term_input.text()
        status_filter = self.status_filter_check.currentText()
        childhood_filter = self.first_childhood_filter_check.currentText()
        
        # Chama o método de busca avançada do DatabaseManager
        families = self.db_manager.search_families(search_term, status_filter, childhood_filter)
        self.populate_families_table(families)
        self.clear_form_and_selection() # Limpa o formulário após uma nova busca
    
    def populate_families_table(self, families: List[Dict]):
        """Popula a tabela de famílias com uma lista de dados."""
        self.families_table.setRowCount(0)
        if not families:
            return
        
        for row_num, family in enumerate(families):
            self.families_table.insertRow(row_num)
            
            created_at_dt = family.get('created_at')
            created_at_display = created_at_dt.strftime('%d/%m/%Y') if isinstance(created_at_dt, datetime) else str(created_at_dt)

            dob = family.get('responsible_dob')
            age = calculate_age(dob) if dob else "N/A"
            
            income = family.get('per_capita_income', 0.0)

            self.families_table.setItem(row_num, 0, QTableWidgetItem(str(family['id'])))
            self.families_table.setItem(row_num, 1, QTableWidgetItem(family['responsible_name']))
            self.families_table.setItem(row_num, 2, QTableWidgetItem(family['responsible_cpf']))
            self.families_table.setItem(row_num, 3, QTableWidgetItem(str(family.get('member_count', 'N/A'))))
            self.families_table.setItem(row_num, 4, QTableWidgetItem(str(age)))
            self.families_table.setItem(row_num, 5, QTableWidgetItem(f"R$ {income:.2f}"))
            self.families_table.setItem(row_num, 6, QTableWidgetItem(family['status']))
            self.families_table.setItem(row_num, 7, QTableWidgetItem(created_at_display))
            
    
    # --- NOVOS MÉTODOS PARA EXPORTAÇÃO ---
    def export_data_to_excel(self):
        """
        Inicia o processo de exportação para Excel, decidindo se exporta
        uma ou todas as famílias com base na seleção atual.
        """
        family_id_to_export = self.current_family_id
        export_all = False

        if not family_id_to_export:
            reply = QMessageBox.question(self, "Exportar Dados",
                "Nenhuma família selecionada. Deseja exportar os dados de TODAS as famílias?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                export_all = True
            else:
                return
        
        default_filename = ""
        if export_all:
            default_filename = f"export_todas_familias_{datetime.now().strftime('%Y-%m-%d')}.xlsx"
        else:
            family = self.db_manager.get_family_by_id(family_id_to_export)
            resp_name = family['responsible_name'].replace(" ", "_")
            default_filename = f"export_{resp_name}_{datetime.now().strftime('%Y-%m-%d')}.xlsx"

        file_path, _ = QFileDialog.getSaveFileName(self, "Salvar Exportação", default_filename, "Arquivos Excel (*.xlsx)")
        if not file_path:
            return

        QApplication.setOverrideCursor(Qt.WaitCursor)
        worker = ExcelExportWorker(
            self.db_manager, 
            self.report_generator, 
            file_path,
            family_id=None if export_all else family_id_to_export
        )
        worker.signals.finished.connect(self.on_export_finished)
        worker.signals.error.connect(self.on_export_error)
        self.thread_pool.start(worker)

    def on_export_finished(self, file_path):
        """Slot chamado quando a exportação é concluída com sucesso."""
        QApplication.restoreOverrideCursor()
        QMessageBox.information(self, "Sucesso", f"Dados exportados com sucesso para:\n{file_path}")

    def on_export_error(self, error_message):
        """Slot chamado quando ocorre um erro durante a exportação."""
        QApplication.restoreOverrideCursor()
        QMessageBox.critical(self, "Erro na Exportação", f"Não foi possível exportar os dados:\n{error_message}")
