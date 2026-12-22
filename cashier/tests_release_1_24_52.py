"""Release 1.24.52: View first in each row; Edit and Delete inside the side panel or window."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES

FRONTEND_SOURCE = Path(settings.BASE_DIR) / "ops_reports" / "frontend" / "src"


def source_of(relative_path):
    return (FRONTEND_SOURCE / relative_path).read_text(encoding="utf-8")


class ViewFirstTests(SimpleTestCase):
    def test_manage_data_rows_have_one_view_button(self):
        page = source_of("pages/ManageData.tsx")
        row = page[page.index("<tr key={row.id}>"):page.index("</tr>))}")]
        # 1.24.59: the View button moved to the last column, on the right.
        self.assertLess(row.index("<td className=\"l\">#{row.id}</td>"), row.index(">Expand</button>"))
        self.assertEqual(row.count("<button"), 1)
        self.assertNotIn(">Change</button>", page)

    def test_the_row_window_holds_delete_and_a_read_only_mode(self):
        form = source_of("components/RowForm.tsx")
        self.assertIn("{onDelete ? <button", form)
        self.assertIn("disabled={readOnly || isSaving}", form)
        self.assertIn("{readOnly ? null : <button", form)
        self.assertIn("onDelete={table.can_delete && editing !== 'new' ? () => { setDeleting(editing); setEditing(null); } : undefined}", source_of("pages/ManageData.tsx"))

    def test_people_rows_have_view_last(self):
        panel = source_of("components/PermissionsPanel.tsx")
        row = panel[panel.index("<tr key={listedPerson.id}"):panel.index("</tr>))}")]
        self.assertLess(row.index("{listedPerson.name}</b>"), row.index(">Expand</button>"))

    def test_side_panel_has_edit_and_delete(self):
        side_panel = source_of("components/PersonPanel.tsx")
        self.assertIn("onClick={onEditAccount}>Edit account details</button>", side_panel)
        self.assertIn("onClick={onDeleteAccount}>Delete account</button>", side_panel)
        self.assertIn("<DeleteDialog table={{ key: 'users', label: 'User accounts' }} row={{ id: deletingPersonId }}", source_of("components/PermissionsPanel.tsx"))

    def test_one_delete_window_is_shared(self):
        self.assertIn("export function DeleteDialog(", source_of("components/DeleteDialog.tsx"))
        self.assertNotIn("function DeleteDialog(", source_of("pages/ManageData.tsx"))


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_53.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
