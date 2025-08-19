# -*- coding: utf-8 -*-

"""
Módulo do Gerenciador de Configuração

Lida com a leitura e escrita do arquivo de configuração 'config.ini'.
"""

import configparser
import logging

class ConfigManager:
    """
    Classe Singleton que gerencia o arquivo de configuração da aplicação.
    """
    _instance = None
    _initialized = False

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(ConfigManager, cls).__new__(cls)
        return cls._instance

    def __init__(self, config_path='config.ini'):
        if self._initialized:
            return
            
        self.config_path = config_path
        print(self.config_path)
        self.config = configparser.ConfigParser()
        self._load_config()
        self._initialized = True

    def _load_config(self):
        """Carrega as configurações do arquivo .ini."""
        try:
            if not self.config.read(self.config_path, encoding='utf-8'):
                logging.error(f"CRÍTICO: Arquivo de configuração '{self.config_path}' não encontrado.")
        except configparser.Error as e:
            logging.error(f"Erro ao carregar o arquivo de configuração: {e}")

    def _save_config(self):
        """Salva as configurações atuais no arquivo .ini."""
        try:
            with open(self.config_path, 'w', encoding='utf-8') as configfile:
                self.config.write(configfile)
            logging.info("Configurações salvas com sucesso.")
        except IOError as e:
            logging.error(f"Erro ao salvar o arquivo de configuração: {e}")

    def get_config(self, section, key, fallback=None):
        """
        Busca um valor de configuração de uma seção específica.
        """
        return self.config.get(section, key, fallback=fallback)

    def set_config(self, section, key, value):
        """
        Define ou atualiza um valor de configuração e salva o arquivo.
        """
        if not self.config.has_section(section):
            self.config.add_section(section)
        self.config.set(section, key, str(value))
        self._save_config()

    # --- MÉTODOS DE CONVENIÊNCIA ---
    
    def get_theme_color(self, key, fallback=None):
        """
        Busca uma cor do tema atual, com um fallback de segurança para evitar erros.
        """
        theme = self.get_config('Appearance', 'theme', fallback='claro')
        section = f"ThemeColors_{theme}"
        
        if fallback is not None:
            return self.get_config(section, key, fallback=fallback)
            
        default_color = '#333333'
        if key == 'primary_color':
            default_color = '#007BFF'
        elif key == 'text_color_light':
            default_color = '#FFFFFF'
            
        return self.get_config(section, key, fallback=default_color)

    def get_font_config(self, key, fallback=None):
        """Busca uma configuração da seção [Font]."""
        return self.get_config('Font', key, fallback=fallback)
        
    def get_db_config(self, key, fallback=None):
        """Busca uma configuração da seção [Database]."""
        return self.get_config('Database', key, fallback=fallback)

    def get_logging_config(self, key, fallback=None):
        """Busca uma configuração da seção [Logging]."""
        return self.get_config('Logging', key, fallback=fallback)

    def get_style_config(self, key, fallback=None):
        """Busca uma configuração da seção [Style]."""
        return self.get_config('Style', key, fallback=fallback)

    def get_firebase_config(self, key, fallback=None):
        """Busca uma configuração da seção [Firebase]."""
        return self.get_config('Firebase', key, fallback=fallback)
