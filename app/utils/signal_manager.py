# -*- coding: utf-8 -*-

"""
Módulo do Gerenciador de Sinais (Singleton)

Centraliza todos os sinais customizados da aplicação para desacoplar
a comunicação entre os diferentes componentes da UI e do core.
"""

from PySide6.QtCore import QObject, Signal

class SignalManager(QObject):
    """
    Classe Singleton que gerencia os sinais globais da aplicação.
    """
    _instance = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(SignalManager, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, 'initialized'):
            super().__init__()
            self.initialized = True

    # Sinal para quando o tema da aplicação é alterado
    theme_updated = Signal()

    # Sinal genérico para quando dados são atualizados (localmente ou via Firebase)
    data_synced = Signal()

    # Sinal específico para atualizações de famílias
    families_updated = Signal()
    
    # Sinais específicos para atualizações de acompanhamentos
    follow_up_added = Signal(int)  # family_id
    follow_up_updated = Signal(int, int)  # family_id, follow_up_id
    follow_up_deleted = Signal(int, int)  # family_id, follow_up_id
    
    # Sinal para atualização de programas sociais
    social_programs_updated = Signal()
    
    # Sinal para atualização de indivíduos do CadÚnico
    cadunico_updated = Signal()
    
    # Sinal para atualização de associações família-programa
    family_programs_updated = Signal(int)  # family_id

    # --- Método para compatibilidade ---
    def emit_data_synced(self):
        """Emite todos os sinais de atualização para compatibilidade com código antigo."""
        self.data_synced.emit()
        self.families_updated.emit()
        self.social_programs_updated.emit()
        self.cadunico_updated.emit()