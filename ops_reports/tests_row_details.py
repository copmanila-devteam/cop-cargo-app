"""Row details panel on every Operations Intelligence table, and combo boxes that keep the chosen value as solid text."""
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

SOURCE_FOLDER = Path(settings.BASE_DIR) / "ops_reports" / "frontend" / "src"


def source_of(relative_path):
    return (SOURCE_FOLDER / relative_path).read_text(encoding="utf-8")


class RowDetailsStandardTests(SimpleTestCase):
    def test_every_page_is_wrapped_once(self):
        app = source_of("App.tsx")
        self.assertEqual(app.count("<RowDetails><PageErrorBoundary key={value}><Page /></PageErrorBoundary></RowDetails>"), 1)

    def test_panel_is_a_side_panel_on_a_computer_and_a_pop_up_on_a_phone(self):
        styles = source_of("styles.css")
        self.assertIn('table[data-rd="on"] [data-rd-hidden]{display:none}', styles)
        self.assertIn(".detail-panel-back{position:fixed;inset:0;z-index:60;display:flex;justify-content:flex-end;", styles)
        self.assertIn(".detail-panel-back,.side-panel-back{justify-content:center;align-items:center;padding:16px}", styles)
        self.assertIn('role="dialog" aria-modal="true"', source_of("components/RowDetails.tsx"))

    def test_grids_and_tables_with_their_own_panel_stay_out(self):
        for relative_path in ("components/PermissionsPanel.tsx", "components/PersonPanel.tsx", "components/SignInCharts.tsx", "components/Pivot.tsx", "components/WeeklyReportPanel.tsx"):
            self.assertIn('data-row-details="off"', source_of(relative_path), relative_path)


class ComboboxSolidTextTests(SimpleTestCase):
    def test_opening_shows_the_chosen_value_as_text(self):
        combobox = source_of("components/Combobox.tsx")
        self.assertIn("setTypedText(selectedLabel); setHasTyped(false);", combobox)
        self.assertIn("placeholder={isOpen ? 'Type to filter' : placeholder}", combobox)
        self.assertNotIn("Type to filter · ${selectedLabel}", combobox)
