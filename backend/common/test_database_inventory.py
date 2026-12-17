from io import StringIO
from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from common.database_inventory import expected_objects, missing_objects


class InventoryCursor:
    def __init__(self, inventory):
        self.inventory = inventory

    def execute(self, sql, params):
        self.rows = self.inventory[
            "tables"
            if "information_schema.tables" in sql
            else "procedures"
            if "information_schema.routines" in sql
            else "triggers"
        ]

    def fetchall(self):
        return [(name,) for name in self.rows]


class DatabaseInventoryTests(SimpleTestCase):
    def test_repository_inventory_and_missing_named_procedure(self):
        expected = expected_objects()
        self.assertEqual(
            {k: len(v) for k, v in expected.items()},
            {"tables": 12, "procedures": 50, "triggers": 8},
        )
        self.assertIn("sp_change_playlist_tracks", expected["procedures"])
        actual = {k: set(v) for k, v in expected.items()}
        actual["procedures"].remove("sp_get_login_user")
        actual["procedures"].add("sp_unrelated")
        self.assertEqual(
            missing_objects(InventoryCursor(actual), "shiyin"),
            {"procedures": ["sp_get_login_user"]},
        )

    def test_default_does_not_claim_trigger_visibility_but_strict_checks_names(self):
        actual = expected_objects()
        actual["triggers"] = set()
        self.assertEqual(missing_objects(InventoryCursor(actual), "shiyin"), {})
        self.assertEqual(
            len(missing_objects(InventoryCursor(actual), "shiyin", strict=True)["triggers"]), 8
        )

    def test_connected_but_incomplete_database_returns_command_error(self):
        connection = MagicMock()
        cursor = connection.__enter__.return_value.cursor.return_value.__enter__.return_value
        cursor.fetchone.side_effect = [
            ("8.0.46", "shiyin", 1, "utf8mb4", "utf8mb4_0900_ai_ci", "+00:00"),
            (12,),
            (0,),
            (0,),
        ]
        with (
            patch(
                "api.management.commands.check_database.database_connection",
                return_value=connection,
            ),
            patch(
                "api.management.commands.check_database.missing_objects",
                return_value={"procedures": ["sp_get_login_user"]},
            ) as inventory,
        ):
            with self.assertRaisesMessage(CommandError, "sp_get_login_user"):
                call_command("check_database", strict=True, stdout=StringIO())
            self.assertTrue(inventory.call_args.kwargs["strict"])
