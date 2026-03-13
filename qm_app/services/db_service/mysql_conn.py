import warnings
from qm_app.services.db_service.sqlserver_conn import SqlServerConn

# Backward compatibility alias with deprecation warning


class MySQLConn(SqlServerConn):
    """
    DEPRECATED: This class has been renamed to SqlServerConn for clarity.
    Please update your imports to use SqlServerConn instead.
    This alias will be removed in a future version.
    """

    def __init__(self):
        warnings.warn(
            "MySQLConn is deprecated and will be removed in a future version. "
            "Please use SqlServerConn instead, as this class actually connects to SQL Server, not MySQL.",
            DeprecationWarning,
            stacklevel=2
        )
        super().__init__()
