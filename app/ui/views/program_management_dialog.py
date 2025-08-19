# -*- coding: utf-8 -*-

"""
Módulo do Diálogo de Gerenciamento de Programas

Define a janela para adicionar ou editar um programa social na lista mestre.
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit,
    QPushButton, QMessageBox, QHBoxLayout, QTextEdit
)
from app.core.database import DatabaseManager

class ProgramManagementDialog(QDialog):
    """
    Janela de diálogo para gerenciar um programa social.
    """
    def __init__(self, program_id=None, parent=None):
        super().__init__(parent)
        self.program_id = program_id
        self.db_manager = DatabaseManager()

        self.setWindowTitle("Gerenciar Programa Social")
        self.setMinimumWidth(400)
        
        self.setup_ui()
        self.connect_signals()

        if self.program_id:
            self.load_data()

    def setup_ui(self):
        """ Configura a interface do diálogo. """
        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.name_input = QLineEdit()
        self.description_input = QTextEdit()

        form_layout.addRow("Nome do Programa:", self.name_input)
        form_layout.addRow("Descrição:", self.description_input)
        
        layout.addLayout(form_layout)

        buttons_layout = QHBoxLayout()
        self.save_button = QPushButton("Salvar")
        self.cancel_button = QPushButton("Cancelar")
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.save_button)
        buttons_layout.addWidget(self.cancel_button)
        layout.addLayout(buttons_layout)

    def connect_signals(self):
        """ Conecta os sinais dos botões. """
        self.save_button.clicked.connect(self.save_data)
        self.cancel_button.clicked.connect(self.reject)

    def load_data(self):
        """ Carrega os dados de um programa existente para edição. """
        program = self.db_manager.get_social_program_by_id(self.program_id)
        if program:
            self.name_input.setText(program['name'])
            self.description_input.setText(program['description'])

    def save_data(self):
        """ Salva os dados do programa. """
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Campo Obrigatório", "O nome do programa é obrigatório.")
            return

        data = {
            'name': name,
            'description': self.description_input.toPlainText().strip()
        }

        try:
            if self.program_id:
                self.db_manager.update_social_program(self.program_id, data)
            else:
                self.db_manager.add_social_program(data)
            self.accept()
        except Exception as e:
            if "UNIQUE constraint failed" in str(e):
                QMessageBox.critical(self, "Erro", "Já existe um programa com este nome.")
            else:
                QMessageBox.critical(self, "Erro de Banco de Dados", f"Não foi possível salvar o programa.\nErro: {e}")
