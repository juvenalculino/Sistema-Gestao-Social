# -*- coding: utf-8 -*-

"""
Módulo de Utilitários de Caminho

Fornece funções para resolver caminhos de recursos de forma robusta,
funcionando tanto em ambiente de desenvolvimento quanto em um executável
criado pelo PyInstaller.
"""

import sys
import os

def resource_path(relative_path: str) -> str:
    """ 
    Obtém o caminho absoluto para o recurso.
    """
    try:
        # PyInstaller cria uma pasta temporária e armazena o caminho em sys._MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        # Se não estiver empacotado, o base_path é o diretório do projeto
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)