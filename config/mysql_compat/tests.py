from types import SimpleNamespace

from django.test import SimpleTestCase

from .base import DatabaseFeatures

GATED = ['can_return_columns_from_insert', 'has_native_uuid_field', 'has_select_for_update_skip_locked',
         'supports_index_column_ordering', 'can_rename_index']


def features(mariadb, version):
    f = DatabaseFeatures(SimpleNamespace(mysql_is_mariadb=mariadb, mysql_version=version))
    f._mysql_storage_engine = 'InnoDB'  # normally read from the server
    return f


class MariaDB104CompatTests(SimpleTestCase):
    def test_xampp_mariadb_104_gets_the_old_behaviour(self):
        f = features(True, (10, 4, 32))
        self.assertEqual(f.minimum_database_version, (10, 4))
        self.assertEqual({n: getattr(f, n) for n in GATED}, dict.fromkeys(GATED, False))

    def test_new_mariadb_and_mysql_keep_django_defaults(self):
        self.assertTrue(all(getattr(features(True, (10, 11, 9)), n) for n in GATED))
        mysql = features(False, (8, 4, 11))
        self.assertEqual(mysql.minimum_database_version, (8, 4))
        self.assertFalse(mysql.can_return_columns_from_insert)  # MySQL never had RETURNING
        self.assertFalse(mysql.has_native_uuid_field)
