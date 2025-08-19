# -*- coding: utf-8 -*-

"""
Módulo do Diálogo de Acompanhamento

Define a janela de diálogo para adicionar ou editar um registro de acompanhamento.
"""

from datetime import datetime
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit,
    QDateEdit, QComboBox, QPushButton, QMessageBox, QHBoxLayout, QTextEdit
)
from app.core.database import DatabaseManager

class FollowUpDialog(QDialog):
    """
    Janela de diálogo para gerenciar um registro de acompanhamento.
    """
    def __init__(self, family_id, follow_up_id=None, parent=None):
        super().__init__(parent)
        self.family_id = family_id
        self.follow_up_id = follow_up_id
        self.db_manager = DatabaseManager()

        self.setWindowTitle("Registro de Acompanhamento")
        self.setMinimumWidth(450)
        
        self.setup_ui()
        self.connect_signals()

        if self.follow_up_id:
            self.load_data()

    def setup_ui(self):
        """ Configura a interface do diálogo. """
        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.date_input = QDateEdit(calendarPopup=True)
        self.date_input.setDate(datetime.now())
        self.date_input.setDisplayFormat("dd/MM/yyyy")
        self.professional_input = QLineEdit()
        
        # --- NOVO CAMPO: Seletor de Setor ---
        self.sector_input = QComboBox()
        self.sector_input.addItems(["CRAS", "CREAS", "CADUNICO"])
        
        self.status_input = QComboBox()
        # --- ALTERAÇÃO: Adicionadas novas opções de status ---
        self.status_input.addItems(["Realizado", "Normal", "Observação", "Pendente", "Agendado", "Cancelado"])
        
        self.description_input = QTextEdit()
        self.description_input.setPlaceholderText("Descreva a visita, encaminhamentos, observações, etc.")

        form_layout.addRow("Data do Acompanhamento:", self.date_input)
        form_layout.addRow("Profissional Responsável:", self.professional_input)
        form_layout.addRow("Setor:", self.sector_input) # Adicionado
        form_layout.addRow("Status:", self.status_input)
        form_layout.addRow("Descrição:", self.description_input)
        
        layout.addLayout(form_layout)

        buttons_layout = QHBoxLayout()
        self.save_button = QPushButton("Salvar")
        self.cancel_button = QPushButton("Cancelar")
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.cancel_button)
        buttons_layout.addWidget(self.save_button)
        layout.addLayout(buttons_layout)

    def connect_signals(self):
        """ Conecta os sinais dos botões. """
        self.save_button.clicked.connect(self.save_data)
        self.cancel_button.clicked.connect(self.reject)

    def load_data(self):
        """ Carrega os dados de um registro existente para edição. """
        record = self.db_manager.get_follow_up_by_id(self.follow_up_id)
        if record:
            self.date_input.setDate(record['follow_up_date'])
            self.professional_input.setText(record['professional_name'] or "")
            self.sector_input.setCurrentText(record.get('sector') or "CRAS") # Adicionado
            self.status_input.setCurrentText(record['status'] or "Normal")
            self.description_input.setText(record['description'] or "")

    def save_data(self):
        """ Salva os dados do acompanhamento no banco de dados. """
        if not self.description_input.toPlainText().strip():
            QMessageBox.warning(self, "Campo Obrigatório", "A descrição é obrigatória.")
            return

        data = {
            'family_id': self.family_id,
            'follow_up_date': self.date_input.date().toString("yyyy-MM-dd"),
            'professional_name': self.professional_input.text(),
            'sector': self.sector_input.currentText(), # Adicionado
            'status': self.status_input.currentText(),
            'description': self.description_input.toPlainText()
        }

        try:
            if self.follow_up_id:
                self.db_manager.update_follow_up(self.follow_up_id, data)
            else:
                self.db_manager.add_follow_up(data)
            
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Erro de Banco de Dados", f"Não foi possível salvar o registro.\nErro: {e}")
