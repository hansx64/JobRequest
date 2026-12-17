"""Django's MySQL backend, plus support for older MariaDB such as XAMPP's 10.4.

Django 6.1 needs MariaDB 10.11+ and assumes its features. On older MariaDB this switches each of those
features back off, with the version checks Django 5.2 and 4.2 used. On MySQL and MariaDB 10.11+ it behaves
exactly like the stock backend.

shortcut: not supported by Django, tested against MariaDB 10.4.32 only; set ENGINE back to
django.db.backends.mysql in config/settings.py once the server has MariaDB 10.11+ or MySQL 8.4+.
"""
from django.db.backends.mysql import base, features, schema
from django.utils.functional import cached_property


def mariadb_before(connection, version):
    return connection.mysql_is_mariadb and connection.mysql_version < version


class DatabaseFeatures(features.DatabaseFeatures):
    @cached_property
    def minimum_database_version(self):
        return (10, 4) if self.connection.mysql_is_mariadb else super().minimum_database_version

    @cached_property
    def can_return_columns_from_insert(self):  # INSERT ... RETURNING: MariaDB 10.5
        return super().can_return_columns_from_insert and not mariadb_before(self.connection, (10, 5))

    @cached_property
    def has_native_uuid_field(self):  # UUID column type: MariaDB 10.7
        return super().has_native_uuid_field and not mariadb_before(self.connection, (10, 7))

    @cached_property
    def has_select_for_update_skip_locked(self):  # MariaDB 10.6
        return not mariadb_before(self.connection, (10, 6))

    @cached_property
    def supports_index_column_ordering(self):  # descending indexes: MariaDB 10.8
        return super().supports_index_column_ordering and not mariadb_before(self.connection, (10, 8))

    @cached_property
    def can_rename_index(self):  # ALTER TABLE ... RENAME INDEX: MariaDB 10.5.2
        return not mariadb_before(self.connection, (10, 5, 2))


class DatabaseSchemaEditor(schema.DatabaseSchemaEditor):
    @property
    def sql_rename_column(self):  # ALTER TABLE ... RENAME COLUMN: MariaDB 10.5.2
        if mariadb_before(self.connection, (10, 5, 2)):
            return 'ALTER TABLE %(table)s CHANGE %(old_column)s %(new_column)s %(type)s'
        return super().sql_rename_column

    def _field_db_check(self, field, field_db_params):
        # Before 10.5.2 a column rename recreates its check constraint, as on MySQL.
        if mariadb_before(self.connection, (10, 5, 2)):
            return field_db_params['check']
        return super()._field_db_check(field, field_db_params)


class DatabaseWrapper(base.DatabaseWrapper):
    features_class = DatabaseFeatures
    SchemaEditorClass = DatabaseSchemaEditor
