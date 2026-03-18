import mysql.connector
from mysql.connector import pooling
import pandas as pd

class SQLTable:
    def __init__(self, db_config, table_name):
        self.db_config = db_config
        self.table_name = table_name
        # Для масштабирования лучше использовать пул соединений, 
        # но для простоты оставим прямое подключение с обработкой ошибок
        try:
            self.connection = mysql.connector.connect(**db_config)
            self.cursor = self.connection.cursor()
            self.columns = []
            if self._check_table_exists():
                self._update_column_names()
        except mysql.connector.Error as err:
            print(f"Error connecting to MySQL: {err}")
            self.connection = None
            self.cursor = None

    # ... (остальные методы требуют удаления пробелов внутри имен, например self.columns вместо self.col umns)