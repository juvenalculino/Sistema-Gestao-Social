# -*- coding: utf-8 -*-

"""
Módulo do Diálogo de Membros da Família com validações avançadas.
"""

import logging
from datetime import datetime
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit,
    QDateEdit, QComboBox, QPushButton, QMessageBox, QHBoxLayout
)
from app.core.database import DatabaseManager
from app.core.validator import validate_cpf, clean_number, validate_nis_format, validate_child_age
from app.utils.helpers import calculate_age
from app.utils.icon_manager import IconManager
from app.ui.widgets.custom_widgets import SuccessButton

class FamilyMemberDialog(QDialog):
    """
    Janela de diálogo para gerenciar um membro da família.
    """
    def __init__(self, family_id, member_id=None, parent=None):
        super().__init__(parent)
        self.family_id = family_id
        self.member_id = member_id
        self.db_manager = DatabaseManager()
        self.config = parent.config if parent else None
        self.icon_manager = IconManager()

        self.responsible_person_dob = None
        family_data = self.db_manager.get_family_by_id(self.family_id)
        if family_data and 'responsible_dob' in family_data:
            self.responsible_person_dob = family_data['responsible_dob']

        self.setWindowTitle("Gerenciar Membro da Família")
        self.setMinimumWidth(400)
        
        self.setup_ui()
        self.connect_signals()

        if self.member_id:
            self.load_member_data()

    def setup_ui(self):
        """ Configura a interface do diálogo. """
        main_layout = QVBoxLayout(self)
        form_layout = QFormLayout()
        form_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self.name_input = QLineEdit()
        self.cpf_input = QLineEdit()
        self.cpf_input.setInputMask("000.000.000-00")
        self.dob_input = QDateEdit(calendarPopup=True)
        self.dob_input.setDisplayFormat("dd/MM/yyyy")
        
        self.gender_input = QComboBox()
        self.gender_input.addItems(["", "Masculino", "Feminino", "Outro", "Não Informar"])
        
        self.nis_input = QLineEdit()
        self.kinship_input = QComboBox()
        self.kinship_input.addItems([
            "Filho(a)", "Cônjuge", "Pai/Mãe", "Irmão/Irmã",
            "Avô/Avó", "Neto(a)", "Outro"
        ])
        self.status_input = QComboBox()
        self.status_input.addItems(["Ativo", "Inativo", "Falecido"])

        form_layout.addRow("Nome Completo:", self.name_input)
        form_layout.addRow("CPF:", self.cpf_input)
        form_layout.addRow("Data de Nascimento:", self.dob_input)
        form_layout.addRow("Gênero:", self.gender_input)
        form_layout.addRow("NIS (se houver):", self.nis_input)
        form_layout.addRow("Parentesco:", self.kinship_input)
        form_layout.addRow("Status:", self.status_input)
        
        main_layout.addLayout(form_layout)

        buttons_layout = QHBoxLayout()
        self.save_button = SuccessButton(" Salvar", self.icon_manager.get_icon("Salvar", "#FFFFFF"))
        self.cancel_button = QPushButton(" Cancelar")
        
        button_min_width = 120
        self.save_button.setMinimumWidth(button_min_width)
        self.cancel_button.setMinimumWidth(button_min_width)
        self.save_button.setIconSize(QSize(16, 16))

        buttons_layout.addStretch()
        buttons_layout.addWidget(self.cancel_button)
        buttons_layout.addWidget(self.save_button)
        main_layout.addLayout(buttons_layout)
        
        self.cpf_input.editingFinished.connect(self.cross_validate_with_cadunico)

    def connect_signals(self):
        """ Conecta os sinais dos botões. """
        self.save_button.clicked.connect(self.save_member)
        self.cancel_button.clicked.connect(self.reject)

    def load_member_data(self):
        """ Carrega os dados de um membro existente para edição. """
        member = self.db_manager.get_member_by_id(self.member_id)
        if member:
            self.name_input.setText(member['name'] or '')
            self.cpf_input.setText(member['cpf'] or '')
            self.dob_input.setDate(member['dob'])
            self.gender_input.setCurrentText(member['gender'] or '')
            self.nis_input.setText(member['nis'] or '')
            self.kinship_input.setCurrentText(member['kinship'] or 'Outro')
            self.status_input.setCurrentText(member['status'] or 'Ativo')

    def _set_field_style(self, widget, valid=True):
        """Aplica um estilo de sucesso ou erro a um campo."""
        if valid:
            widget.setStyleSheet("")
        else:
            error_color = self.config.get_theme_color('error_color', '#EF4444') if self.config else '#EF4444'
            widget.setStyleSheet(f"border: 1px solid {error_color};")

    def _reset_field_styles(self):
        """Reseta o estilo de todos os campos do formulário."""
        self._set_field_style(self.name_input)
        self._set_field_style(self.cpf_input)
        self._set_field_style(self.nis_input)
        self._set_field_style(self.dob_input)

    def save_member(self):
        """ Salva os dados do membro no banco de dados com validações robustas. """
        self._reset_field_styles()

        name = self.name_input.text().strip()
        cpf = clean_number(self.cpf_input.text())
        nis = self.nis_input.text().strip()
        dob = self.dob_input.date().toPython()
        kinship = self.kinship_input.currentText()
        status = self.status_input.currentText()

        # --- VALIDAÇÕES DE ENTRADA ---
        if len(name) < 3:
            QMessageBox.warning(self, "Nome Inválido", "O nome do membro deve ter no mínimo 3 caracteres."); self._set_field_style(self.name_input, False); return
        if not cpf or not validate_cpf(cpf):
            QMessageBox.warning(self, "CPF Inválido", "O CPF do membro é obrigatório e deve ser válido."); self._set_field_style(self.cpf_input, False); return
        if dob >= datetime.now().date():
            QMessageBox.warning(self, "Data Inválida", "A data de nascimento não pode ser no futuro."); self._set_field_style(self.dob_input, False); return
        
        # --- NOVAS VALIDAÇÕES DE LÓGICA ---
        age = calculate_age(dob)
        if age > 120:
            QMessageBox.warning(self, "Idade Inválida", "A idade do membro não pode ser superior a 120 anos."); self._set_field_style(self.dob_input, False); return
        
        if status == "Falecido":
            nis = "" # Limpa o NIS se o membro for falecido

        # --- VALIDAÇÕES DE DUPLICIDADE (CORRIGIDAS) ---
        existing_responsible = self.db_manager.get_family_by_cpf(cpf)
        if existing_responsible:
            QMessageBox.warning(self, "CPF Duplicado", f"Este CPF já pertence a um responsável de família: {existing_responsible['responsible_name']}."); self._set_field_style(self.cpf_input, False); return
        
        existing_member = self.db_manager.get_member_by_cpf(cpf)
        if existing_member and existing_member['id'] != self.member_id:
            QMessageBox.warning(self, "CPF Duplicado", f"Este CPF já pertence a outro membro: {existing_member['name']}."); self._set_field_style(self.cpf_input, False); return

        if nis:
            if not validate_nis_format(nis):
                QMessageBox.warning(self, "NIS Inválido", "O NIS deve conter 11 dígitos numéricos."); self._set_field_style(self.nis_input, False); return
            
            existing_responsible_nis = self.db_manager.get_family_by_nis(nis)
            if existing_responsible_nis:
                 QMessageBox.warning(self, "NIS Duplicado", f"Este NIS já pertence a um responsável de família: {existing_responsible_nis['responsible_name']}."); self._set_field_style(self.nis_input, False); return

            existing_member_nis = self.db_manager.get_member_by_nis(nis)
            if existing_member_nis and existing_member_nis['id'] != self.member_id:
                QMessageBox.warning(self, "NIS Duplicado", f"Este NIS já pertence a outro membro: {existing_member_nis['name']}."); self._set_field_style(self.nis_input, False); return

        if kinship == "Cônjuge" and self.db_manager.has_spouse(self.family_id, self.member_id):
            QMessageBox.warning(self, "Erro de Lógica", "Esta família já possui um cônjuge cadastrado."); return

        # Validações de Lógica Familiar Avançada
        if self.responsible_person_dob:
            resp_age = calculate_age(self.responsible_person_dob)
            if kinship == "Filho(a)" and not validate_child_age(dob, self.responsible_person_dob):
                QMessageBox.warning(self, "Erro de Lógica", "A idade do(a) filho(a) é incompatível com a do responsável."); self._set_field_style(self.dob_input, False); return
            if kinship == "Pai/Mãe" and age < (resp_age + 16):
                QMessageBox.warning(self, "Erro de Lógica", "O Pai/Mãe deve ser pelo menos 16 anos mais velho(a) que o responsável."); self._set_field_style(self.dob_input, False); return
            if kinship == "Avô/Avó" and age < (resp_age + 30):
                QMessageBox.warning(self, "Erro de Lógica", "O Avô/Avó deve ser pelo menos 30 anos mais velho(a) que o responsável."); self._set_field_style(self.dob_input, False); return

        member_data = {'family_id': self.family_id, 'name': name, 'cpf': cpf, 'dob': self.dob_input.date().toString("yyyy-MM-dd"), 'gender': self.gender_input.currentText(), 'nis': nis, 'kinship': kinship, 'status': status}

        try:
            if self.member_id:
                self.db_manager.update_member(self.member_id, member_data)
                QMessageBox.information(self, "Sucesso", "Membro atualizado com sucesso!")
            else:
                self.db_manager.add_member(member_data)
                QMessageBox.information(self, "Sucesso", "Membro incluído com sucesso!")
            
            self.accept()
        except Exception as e:
            logging.error(f"Erro ao salvar membro: {e}")
            QMessageBox.critical(self, "Erro de Banco de Dados", f"Não foi possível salvar o membro.\nErro: {e}")

    def cross_validate_with_cadunico(self):
        """Verifica se o CPF existe no CadÚnico e sugere importar dados."""
        cpf = clean_number(self.cpf_input.text())
        if not validate_cpf(cpf): return

        cadunico_person = self.db_manager.get_cadunico_individual_by_cpf(cpf)
        if cadunico_person:
            reply = QMessageBox.question(self, "Registro Encontrado",
                                         f"A pessoa '{cadunico_person['name']}' já possui um registro no CadÚnico.\n\nDeseja importar os dados para este membro?",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                self.name_input.setText(cadunico_person['name'])
                self.nis_input.setText(cadunico_person['nis'] or '')
                self.dob_input.setDate(cadunico_person['dob'])
