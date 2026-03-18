import mysql.connector
from mysql.connector import Error
import pandas as pd
import os
import datetime
import json
import matplotlib.pyplot as plt

# Настройки отображения Pandas
pd.set_option('display.max_rows', None)
pd.set_option('display.width', None)

class SQLTable:
    def __init__(self, db_config, table_name):
        """
        Инициализация подключения к БД и проверка таблицы.
        :param db_config: dict с ключами 'user', 'password', 'host', 'database'
        :param table_name: имя таблицы
        """
        self.db_config = db_config
        self.table_name = table_name
        self.connection = None
        self.cursor = None
        self.columns = []

        try:
            self.connection = mysql.connector.connect(**db_config)
            if self.connection.is_connected():
                self.cursor = self.connection.cursor()
                print(f"Успешное подключение к базе данных '{db_config['database']}'")
                
                # Проверка существования таблицы
                if not self._check_table_exists():
                    print(f"Предупреждение: Таблица '{self.table_name}' не найдена. Используйте create_table().")
                else:
                    self._update_column_names()
            else:
                raise Error("Не удалось подключиться к базе данных.")
        except Error as e:
            print(f"Ошибка подключения к MySQL: {e}")
            raise

    def _check_table_exists(self):
        """Проверяет существование таблицы."""
        query = "SHOW TABLES LIKE %s"
        self.cursor.execute(query, (self.table_name,))
        return self.cursor.fetchone() is not None

    def _update_column_names(self):
        """Обновляет список колонок таблицы."""
        query = f"SHOW COLUMNS FROM `{self.table_name}`"
        self.cursor.execute(query)
        self.columns = [row[0] for row in self.cursor.fetchall()]

    # --- CRUD Operations ---

    def create_table(self, columns_dict):
        """
        Создает таблицу с автоинкрементируемым ID.
        :param columns_dict: {'col_name': 'INT', 'col_name': 'VARCHAR(255)'}
        """
        col_defs = ', '.join([f"`{k}` {v}" for k, v in columns_dict.items()])
        query = f"""
        CREATE TABLE IF NOT EXISTS `{self.table_name}` (
            `id` INT AUTO_INCREMENT PRIMARY KEY,
            {col_defs}
        )
        """
        try:
            self.cursor.execute(query)
            self.connection.commit()
            self._update_column_names()
            print(f"Таблица '{self.table_name}' создана/обновлена. Колонки: {self.columns}")
        except Error as e:
            print(f"Ошибка создания таблицы: {e}")
            self.connection.rollback()

    def insert_row(self, data_dict):
        """Вставляет одну строку."""
        cols = ', '.join([f"`{k}`" for k in data_dict.keys()])
        placeholders = ', '.join(['%s'] * len(data_dict))
        values = tuple(data_dict.values())
        
        query = f"INSERT INTO `{self.table_name}` ({cols}) VALUES ({placeholders})"
        try:
            self.cursor.execute(query, values)
            self.connection.commit()
            print(f"Добавлена строка с ID: {self.cursor.lastrowid}")
        except Error as e:
            print(f"Ошибка вставки: {e}")
            self.connection.rollback()

    def fetch_all(self):
        """Возвращает всю таблицу как DataFrame."""
        query = f"SELECT * FROM `{self.table_name}`"
        return self._execute_select_query(query)

    def fetch_by_id(self, row_id):
        """Выбирает строку по ID (предполагается, что PK называется 'id')."""
        query = f"SELECT * FROM `{self.table_name}` WHERE `id` = %s"
        return self._execute_select_query(query, (row_id,))

    def update_row(self, column_name, new_value, row_id):
        """Обновляет значение колонки для конкретной строки по ID."""
        query = f"UPDATE `{self.table_name}` SET `{column_name}` = %s WHERE `id` = %s"
        try:
            self.cursor.execute(query, (new_value, row_id))
            self.connection.commit()
            print(f"Обновлено строк: {self.cursor.rowcount}")
        except Error as e:
            print(f"Ошибка обновления: {e}")
            self.connection.rollback()

    def delete_row(self, row_id):
        """Удаляет строку по ID."""
        query = f"DELETE FROM `{self.table_name}` WHERE `id` = %s"
        try:
            self.cursor.execute(query, (row_id,))
            self.connection.commit()
            print(f"Удалено строк: {self.cursor.rowcount}")
        except Error as e:
            print(f"Ошибка удаления: {e}")
            self.connection.rollback()

    def drop_table(self):
        """Удаляет таблицу."""
        query = f"DROP TABLE IF EXISTS `{self.table_name}`"
        try:
            self.cursor.execute(query)
            self.connection.commit()
            print(f"Таблица '{self.table_name}' удалена.")
        except Error as e:
            print(f"Ошибка удаления таблицы: {e}")

    # --- Helper Methods ---

    def _execute_select_query(self, query, params=None):
        """Внутренний метод для выполнения SELECT и возврата DataFrame."""
        try:
            if params:
                self.cursor.execute(query, params)
            else:
                self.cursor.execute(query)
            
            rows = self.cursor.fetchall()
            if not rows:
                return pd.DataFrame()
            
            columns = [desc[0] for desc in self.cursor.description]
            return pd.DataFrame(rows, columns=columns)
        except Error as e:
            print(f"Ошибка выполнения запроса: {e}")
            return pd.DataFrame()

    def export_to_csv(self, filename=None):
        """Экспорт таблицы в CSV."""
        df = self.fetch_all()
        if df.empty:
            print("Таблица пуста.")
            return
        
        if not filename:
            timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"{self.table_name}_{timestamp}.csv"
        
        df.to_csv(filename, index=False)
        print(f"Данные экспортированы в {filename}")

    def import_from_csv(self, filepath):
        """Импорт данных из CSV (требуется соответствие колонок)."""
        df = pd.read_csv(filepath)
        # Фильтрация колонок, которые есть в БД
        valid_cols = [c for c in df.columns if c in self.columns]
        if not valid_cols:
            print("Нет совпадающих колонок для импорта.")
            return

        df = df[valid_cols]
        
        # Подготовка данных для вставки
        cols_str = ', '.join([f"`{c}`" for c in df.columns])
        placeholders = ', '.join(['%s'] * len(df.columns))
        query = f"INSERT INTO `{self.table_name}` ({cols_str}) VALUES ({placeholders})"
        
        try:
            data_tuples = [tuple(x) for x in df.to_records(index=False)]
            self.cursor.executemany(query, data_tuples)
            self.connection.commit()
            print(f"Импортировано {len(data_tuples)} строк.")
        except Error as e:
            print(f"Ошибка импорта: {e}")
            self.connection.rollback()

    def close(self):
        """Закрытие соединения."""
        if self.cursor:
            self.cursor.close()
        if self.connection and self.connection.is_connected():
            self.connection.close()
            print("Соединение закрыто.")

    def __del__(self):
        self.close()

# ==========================================
# ПРИМЕР ИСПОЛЬЗОВАНИЯ (Конфигурация)
# ==========================================

if __name__ == "__main__":
    # 1. Конфигурация подключения (ЗАМЕНИТЕ НА ВАШИ ДАННЫЕ)
    # Не забудьте добавить ваш IP в панель управления Jino (MySQL -> Разрешенные IP)
    db_config = {
        'user': 'j1498375',           # Ваш пользователь
        'password': 'b5f!g9Lemsyh',   # Ваш пароль
        'host': 'srv48-h-st.jino.ru', # Хост сервера
        'database': 'j1498375_test1'  # Имя базы данных
    }

    try:
        # 2. Инициализация класса
        # Создаем объект для работы с таблицей 'users'
        table = SQLTable(db_config, 'users')

        # 3. Создание таблицы (если не существует)
        # Определяем структуру: имя колонки -> тип SQL
        schema = {
            'username': 'VARCHAR(50)',
            'email': 'VARCHAR(100)',
            'age': 'INT',
            'created_at': 'DATETIME DEFAULT CURRENT_TIMESTAMP'
        }
        table.create_table(schema)

        # 4. CRUD Операции
        
        # CREATE: Добавление данных
        print("\n--- Добавление данных ---")
        table.insert_row({
            'username': 'ivan_dev',
            'email': 'ivan@example.com',
            'age': 25
        })
        table.insert_row({
            'username': 'maria_admin',
            'email': 'maria@example.com',
            'age': 30
        })

        # READ: Чтение всех данных
        print("\n--- Все данные ---")
        df_all = table.fetch_all()
        print(df_all)

        # UPDATE: Обновление данных (возраст пользователя с ID=1)
        print("\n--- Обновление данных ---")
        table.update_row('age', 26, 1)

        # DELETE: Удаление (например, если бы мы хотели удалить ID=2)
        # table.delete_row(2)

        # Экспорт в CSV
        print("\n--- Экспорт ---")
        table.export_to_csv()

    except Exception as e:
        print(f"Критическая ошибка в примере использования: {e}"