# -*- coding: utf-8 -*-

"""
Módulo da View de Configurações

Esta tela oferece opções de manutenção do sistema, como a criação e
restauração de backups.
"""

import logging
import os
from datetime import datetime
from PySide6.QtCore import QDir, QSize, QUrl
from PySide6.QtGui import QFont, QDesktopServices
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel,
    QPushButton, QMessageBox, QGroupBox, QFileDialog, QComboBox, QHBoxLayout,
    QListWidget, QListWidgetItem
)
from app.utils.config_manager import ConfigManager
from app.core.backup_manager import BackupManager, BackupError
from app.core.database import DatabaseManager
from app.utils.icon_manager import IconManager
from app.utils.signal_manager import SignalManager

class SettingsView(QWidget):
    """
    Widget que representa a tela de Configurações.
    """
    def __init__(self, config: ConfigManager, parent=None):
        super().__init__(parent)
        self.config = config
        self.backup_manager = BackupManager()
        self.icon_manager = IconManager()
        self.setup_ui()
        self.apply_styles()
        self.connect_signals()
        self.load_current_settings()
        self.load_available_backups() # Carrega a lista de backups ao iniciar
        logging.info("SettingsView inicializada.")

    def setup_ui(self):
        """ Configura a interface da view. """
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(25, 25, 25, 25)
        main_layout.setSpacing(20)

        self.title_label = QLabel("Configurações do Sistema")
        main_layout.addWidget(self.title_label)

        # Painel de Aparência
        theme_group = QGroupBox("Aparência")
        theme_layout = QVBoxLayout(theme_group)
        theme_form_layout = QHBoxLayout()
        theme_form_layout.addWidget(QLabel("Tema do Aplicativo:"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Claro", "Escuro"])
        theme_form_layout.addWidget(self.theme_combo)
        theme_form_layout.addWidget(QLabel("Cor Principal:"))
        self.color_combo = QComboBox()
        self.color_combo.addItem("Azul Padrão", userData="#007BFF")
        self.color_combo.addItem("Verde", userData="#198754")
        self.color_combo.addItem("Roxo", userData="#6f42c1")
        self.color_combo.addItem("Laranja", userData="#fd7e14")
        theme_form_layout.addWidget(self.color_combo)
        self.apply_theme_button = QPushButton("Aplicar")
        theme_form_layout.addWidget(self.apply_theme_button)
        theme_form_layout.addStretch()
        theme_layout.addLayout(theme_form_layout)
        main_layout.addWidget(theme_group)

        # --- PAINEL DE BACKUP E RESTAURAÇÃO ATUALIZADO ---
        backup_group = QGroupBox("Backup e Restauração")
        backup_layout = QVBoxLayout(backup_group)
        
        # Seção de Criação de Backup
        backup_layout.addWidget(QLabel("Crie uma cópia de segurança de todos os dados do sistema."))
        self.backup_button = QPushButton(" Criar Backup Manual Agora")
        self.backup_button.setIcon(self.icon_manager.get_icon("Salvar"))
        self.backup_button.setIconSize(QSize(16, 16))
        backup_layout.addWidget(self.backup_button)
        
        # Seção de Restauração
        backup_layout.addWidget(QLabel("Selecione um backup para restaurar o sistema. A aplicação precisará ser reiniciada."))
        self.backup_list = QListWidget()
        self.backup_list.setFixedHeight(150) # Altura fixa para a lista
        backup_layout.addWidget(self.backup_list)
        
        self.restore_button = QPushButton(" Restaurar Backup Selecionado")
        self.restore_button.setIcon(self.icon_manager.get_icon("Restaurar"))
        self.restore_button.setIconSize(QSize(16, 16))
        self.restore_button.setEnabled(False) # Desabilitado por padrão
        backup_layout.addWidget(self.restore_button)
        
        main_layout.addWidget(backup_group)
        
        # Painel de Dados e Manutenção
        data_group = QGroupBox("Dados e Manutenção")
        data_layout = QVBoxLayout(data_group)
        self.logs_button = QPushButton(" Abrir Pasta de Logs")
        self.logs_button.setIcon(self.icon_manager.get_icon("Buscar"))
        self.logs_button.setIconSize(QSize(16, 16))
        data_layout.addWidget(self.logs_button)
        main_layout.addWidget(data_group)
        
        main_layout.addStretch()

    def apply_styles(self):
        """ Aplica os estilos dinâmicos que dependem do tema. """
        title_font = QFont(self.config.get_font_config('family'), int(self.config.get_font_config('size_large', 18)))
        title_font.setBold(True)
        self.title_label.setFont(title_font)
        self.title_label.setStyleSheet(f"color: {self.config.get_theme_color('primary_color')};")

    def connect_signals(self):
        """ Conecta os sinais dos widgets. """
        self.backup_button.clicked.connect(self.run_manual_backup)
        self.restore_button.clicked.connect(self.run_restore_backup)
        self.backup_list.currentItemChanged.connect(lambda item: self.restore_button.setEnabled(item is not None))
        self.apply_theme_button.clicked.connect(self.apply_theme_settings)
        self.logs_button.clicked.connect(self.open_logs_folder)

    def load_current_settings(self):
        """ Carrega as configurações atuais e define os valores na UI. """
        current_theme = self.config.get_config('Appearance', 'theme', fallback='claro')
        self.theme_combo.setCurrentText(current_theme.capitalize())
        current_color = self.config.get_config('ThemeColors_claro', 'primary_color', fallback='#007BFF')
        index = self.color_combo.findData(current_color)
        if index != -1: self.color_combo.setCurrentIndex(index)

    def apply_theme_settings(self):
        """ Salva a nova configuração de tema e cor, e atualiza a aplicação. """
        selected_theme = self.theme_combo.currentText().lower()
        selected_color = self.color_combo.currentData()
        self.config.set_config('Appearance', 'theme', selected_theme)
        self.config.set_config('ThemeColors_claro', 'primary_color', selected_color)
        self.config.set_config('ThemeColors_escuro', 'primary_color', selected_color)
        SignalManager().theme_updated.emit()
        QMessageBox.information(self, "Configurações Aplicadas", "O tema e a cor foram alterados com sucesso!")

    def open_logs_folder(self):
        """ Abre o diretório onde os logs da aplicação são salvos. """
        log_file_path = "app.log"
        log_dir = os.path.dirname(os.path.abspath(log_file_path))
        if os.path.exists(log_dir):
            QDesktopServices.openUrl(QUrl.fromLocalFile(log_dir))
        else:
            QMessageBox.warning(self, "Diretório não encontrado", f"Não foi possível localizar o diretório de logs:\n{log_dir}")

    def run_manual_backup(self):
        """ Executa o processo de backup manual. """
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        default_filename = f"backup_manual_{timestamp}.db"
        dialog = QFileDialog(self, "Salvar Backup", QDir.homePath(), "Arquivos de Banco de Dados (*.db)")
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setDefaultSuffix("db")
        dialog.selectFile(default_filename)
        if not dialog.exec(): return

        backup_path = dialog.selectedFiles()[0]
        self.backup_button.setText("Criando backup...")
        self.backup_button.setEnabled(False)
        try:
            self.backup_manager.create_manual_backup(backup_path)
            QMessageBox.information(self, "Backup Concluído", f"O backup foi criado com sucesso!\nSalvo em: {backup_path}")
            self.load_available_backups() # Atualiza a lista após criar um novo backup
        except BackupError as e:
            QMessageBox.critical(self, "Falha no Backup", f"Ocorreu um erro ao criar o backup:\n{e}")
        finally:
            self.backup_button.setText(" Criar Backup Manual Agora")
            self.backup_button.setEnabled(True)
            
    # --- NOVOS MÉTODOS PARA RESTAURAÇÃO ---
    def load_available_backups(self):
        """Carrega a lista de backups disponíveis na QListWidget."""
        self.backup_list.clear()
        self.restore_button.setEnabled(False)
        backups = self.backup_manager.list_available_backups()
        if not backups:
            self.backup_list.addItem("Nenhum backup encontrado.")
            self.backup_list.setEnabled(False)
        else:
            self.backup_list.setEnabled(True)
            for backup_file in backups:
                self.backup_list.addItem(QListWidgetItem(backup_file))

    def run_restore_backup(self):
        """Executa o processo de restauração de um backup selecionado."""
        current_item = self.backup_list.currentItem()
        if not current_item:
            QMessageBox.warning(self, "Seleção Necessária", "Por favor, selecione um backup da lista para restaurar.")
            return

        backup_filename = current_item.text()
        
        reply = QMessageBox.question(
            self, "Confirmar Restauração",
            f"<b>ATENÇÃO:</b> Esta ação substituirá todos os dados atuais pelo conteúdo do backup <b>'{backup_filename}'</b>.<br><br>"
            "Todos os dados não salvos em backup serão perdidos.<br><br>"
            "Deseja continuar?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.No:
            return

        try:
            self.restore_button.setText("Restaurando...")
            self.restore_button.setEnabled(False)
            
            # É crucial fechar a conexão do DB antes de restaurar
            DatabaseManager().close_connection() 
            
            self.backup_manager.restore_backup(backup_filename)
            
            QMessageBox.information(
                self, "Restauração Concluída",
                "O backup foi restaurado com sucesso.\n\n<b>A aplicação precisa ser reiniciada para que as alterações entrem em vigor.</b>"
            )
            # Idealmente, aqui você fecharia a aplicação
            # QApplication.instance().quit()
        except (BackupError, FileNotFoundError) as e:
            QMessageBox.critical(self, "Falha na Restauração", f"Ocorreu um erro ao restaurar o backup:\n{e}")
        finally:
            self.restore_button.setText(" Restaurar Backup Selecionado")
            self.restore_button.setEnabled(True)

