# -*- coding: utf-8 -*-

"""
Módulo do Diálogo de Detalhes da Associação

Define a janela para coletar os detalhes e a data a serem aplicados
a um ou mais programas sociais sendo associados a uma família.
"""

from datetime import datetime
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout,
    QPushButton, QHBoxLayout, QDateEdit, QLineEdit
)

class AssociateProgramDialog(QDialog):
    """
    Janela de diálogo para coletar detalhes da associação.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Detalhes da Associação")
        self.setMinimumWidth(400)
        
        self.setup_ui()
        self.connect_signals()

    def setup_ui(self):
        """ Configura a interface do diálogo. """
        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.benefit_input = QLineEdit()
        self.benefit_input.setPlaceholderText("Ex: Cesta Básica, 1/4 do salário, etc.")
        self.date_input = QDateEdit(calendarPopup=True)
        self.date_input.setDate(datetime.now())
        self.date_input.setDisplayFormat("dd/MM/yyyy")

        form_layout.addRow("Detalhes do Benefício (Opcional):", self.benefit_input)
        form_layout.addRow("Data:", self.date_input)
        
        layout.addLayout(form_layout)

        buttons_layout = QHBoxLayout()
        self.save_button = QPushButton("Confirmar")
        self.cancel_button = QPushButton("Cancelar")
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.save_button)
        buttons_layout.addWidget(self.cancel_button)
        layout.addLayout(buttons_layout)

    def connect_signals(self):
        """ Conecta os sinais dos botões. """
        self.save_button.clicked.connect(self.accept) # Apenas aceita o diálogo
        self.cancel_button.clicked.connect(self.reject)

    def get_details(self):
        """ Retorna os dados inseridos no formulário. """
        return {
            'benefit_details': self.benefit_input.text().strip(),
            'start_date': self.date_input.date().toString("yyyy-MM-dd")
        }
