# -*- coding: utf-8 -*-

"""
Módulo do Diálogo de Gerenciamento de Programas da Família

Define a janela para gerenciar todos os programas associados a uma família
usando uma lista de checkboxes.
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QScrollArea, QWidget,
    QPushButton, QHBoxLayout, QCheckBox, QDialogButtonBox, QLabel
)
from app.core.database import DatabaseManager

class FamilyProgramManagementDialog(QDialog):
    """
    Janela de diálogo para gerenciar os programas de uma família.
    """
    def __init__(self, family_id, parent=None):
        super().__init__(parent)
        self.family_id = family_id
        self.db_manager = DatabaseManager()
        self.program_checkboxes = []

        self.setWindowTitle("Gerenciar Programas da Família")
        self.setMinimumSize(400, 500)
        
        self.setup_ui()
        self.load_programs()

    def setup_ui(self):
        """ Configura a interface do diálogo. """
        main_layout = QVBoxLayout(self)
        
        info_label = QLabel("Marque os programas que esta família participa:")
        main_layout.addWidget(info_label)

        # ScrollArea para a lista de programas
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        
        # Widget e layout para os checkboxes
        container_widget = QWidget()
        self.checkbox_layout = QVBoxLayout(container_widget)
        
        scroll_area.setWidget(container_widget)
        main_layout.addWidget(scroll_area)

        # Botões
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box)

    def load_programs(self):
        """ Carrega todos os programas disponíveis e marca os associados à família. """
        all_programs = self.db_manager.get_all_social_programs()
        associated_programs = self.db_manager.get_family_associations(self.family_id)
        associated_program_ids = {prog['program_id'] for prog in associated_programs}

        for program in all_programs:
            checkbox = QCheckBox(program['name'])
            checkbox.setProperty("program_id", program['id'])
            
            if program['id'] in associated_program_ids:
                checkbox.setChecked(True)
            
            self.checkbox_layout.addWidget(checkbox)
            self.program_checkboxes.append(checkbox)

    def get_selected_program_ids(self):
        """ Retorna uma lista com os IDs dos programas selecionados. """
        selected_ids = []
        for checkbox in self.program_checkboxes:
            if checkbox.isChecked():
                selected_ids.append(checkbox.property("program_id"))
        return selected_ids
