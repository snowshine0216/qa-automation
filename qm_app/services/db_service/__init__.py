# Note: SQL Server warning 8153 (null values in aggregates) is handled at the
# SQL execution level in etl_service.py using SET ANSI_WARNINGS OFF.
# Python's warnings.filterwarnings does NOT work for pyodbc because it raises
# SQL Server warnings as pyodbc.Error exceptions, not Python warnings.
