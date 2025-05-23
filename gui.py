import sys
import os
from datetime import datetime
from pathlib import Path
from typing import Optional # <--- ADDED THIS IMPORT

from PySide6.QtGui import QIcon, QPixmap, QPalette, QColor, Qt, QCursor
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget,
    QGroupBox, QFormLayout, QGridLayout,
    QVBoxLayout, QHBoxLayout, QSplitter,
    QPushButton, QComboBox, QMessageBox,
    QTableWidget, QTableWidgetItem, QLineEdit,
    QLabel, QTextEdit, QDateEdit, QFileDialog,
    QHeaderView, QSizePolicy, QSpacerItem, QProgressBar, QMenu
)
from PySide6.QtCore import Qt, QDate


from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from config import Config
from db import Database # Assuming db.py is in the same directory or PYTHONPATH
from parser import load_eml_folder # Assuming parser.py is accessible
from classifier import classify_email_record # Assuming classifier.py is accessible


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        # set window icon if available
        icon_path = r"D:\Dev\Tenderbot\branding\icon.ico" # Consider making this configurable or relative
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.setWindowTitle("Tenderbot")
        self.cfg = Config()
        self.db = None
        self._current_rows = [] 
        self._new_yes_ids = set()

        self._build_ui()
        self._restore_state()

    def _build_ui(self):
        central = QWidget()
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(4)

        logo_path = r"D:\Dev\Tenderbot\branding\logo_white.png" 
        if os.path.exists(logo_path):
            lbl_logo = QLabel()
            pix = QPixmap(logo_path)
            lbl_logo.setPixmap(pix)
            lbl_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
            main_layout.addWidget(lbl_logo)

        controls = QWidget()
        ctl_layout = QHBoxLayout(controls)
        ctl_layout.setContentsMargins(0, 0, 0, 0)
        ctl_layout.setSpacing(8)

        inputs = QGroupBox("Inputs")
        inp = QGridLayout(inputs)
        inp.setSpacing(4)
        self.folder_edit = QLineEdit(readOnly=True)
        btn_folder = QPushButton("…")
        btn_folder.clicked.connect(self._sel_folder)
        inp.addWidget(QLabel("Folder:"), 0, 0)
        inp.addWidget(self.folder_edit, 0, 1)
        inp.addWidget(btn_folder, 0, 2)

        self.db_edit = QLineEdit(readOnly=True)
        btn_db = QPushButton("…")
        btn_db.clicked.connect(self._sel_db)
        inp.addWidget(QLabel("Database:"), 1, 0)
        inp.addWidget(self.db_edit, 1, 1)
        inp.addWidget(btn_db, 1, 2)

        btn_process = QPushButton("Process All New")
        btn_process.clicked.connect(self._process_all)
        inp.addWidget(btn_process, 2, 0, 1, 3)
        ctl_layout.addWidget(inputs, 3)

        filters = QGroupBox("Filters")
        flt = QFormLayout(filters)
        flt.setSpacing(4)
        self.conf_cb = QComboBox()
        self.conf_cb.addItems(["Any", ">= 0.5", ">= 0.7", ">= 0.9"])
        flt.addRow("Confidence:", self.conf_cb)
        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("yyyy-MM-dd")
        self.date_from.setDate(QDate(2000, 1, 1))
        flt.addRow("Date From:", self.date_from)
        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("yyyy-MM-dd")
        self.date_to.setDate(QDate.currentDate())
        flt.addRow("Date To:", self.date_to)
        btn_clear = QPushButton("Clear Filters")
        btn_clear.clicked.connect(self._clear_filters)
        flt.addRow(btn_clear)
        btn_apply = QPushButton("Apply Filters")
        btn_apply.clicked.connect(self._load_table)
        flt.addRow(btn_apply)
        ctl_layout.addWidget(filters, 2)

        export = QGroupBox("Export to Excel")
        exp = QVBoxLayout(export)
        exp.setSpacing(4)
        self.export_mode = QComboBox()
        self.export_mode.addItems(["New Matches", "All Matches in View"])
        exp.addWidget(self.export_mode)
        exp.addSpacerItem(QSpacerItem(1,1, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)) # Better spacer
        btn_export = QPushButton("Export")
        btn_export.clicked.connect(self._export_xlsx)
        exp.addWidget(btn_export)
        # exp.addStretch() # QVBoxLayout often doesn't need addStretch() if last item is a widget
        ctl_layout.addWidget(export, 1)

        main_split = QSplitter(Qt.Orientation.Vertical)
        main_split.setHandleWidth(6)
        main_split.addWidget(controls)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Date", "From", "Subject", "Decision", "Confidence", "File"]
        )
        self.table.setSortingEnabled(True)
        hdr = self.table.horizontalHeader()
        for i in range(self.table.columnCount()):
            hdr.setSectionResizeMode(i, QHeaderView.ResizeMode.Interactive)
        hdr.setStretchLastSection(True)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_context_menu)
        self.table.cellClicked.connect(self._row_selected)
        main_split.addWidget(self.table)

        bottom_split = QSplitter(Qt.Orientation.Horizontal)
        bottom_split.setHandleWidth(6)
        bp = QWidget(); bl = QVBoxLayout(bp)
        bl.setContentsMargins(0,0,0,0)
        bl.addWidget(QLabel("Body:"))
        self.body_view = QTextEdit(readOnly=True)
        bl.addWidget(self.body_view)
        bottom_split.addWidget(bp)
        rp = QWidget(); rl = QVBoxLayout(rp)
        rl.setContentsMargins(0,0,0,0)
        rl.addWidget(QLabel("Reasons:"))
        self.reasons_view = QTextEdit(readOnly=True)
        rl.addWidget(self.reasons_view)
        bottom_split.addWidget(rp)
        bottom_split.setStretchFactor(0, 1)
        bottom_split.setStretchFactor(1, 1)
        main_split.addWidget(bottom_split)

        main_split.setStretchFactor(0, 1) # Controls
        main_split.setStretchFactor(1, 5) # Table
        main_split.setStretchFactor(2, 3) # Details
        main_layout.addWidget(main_split)

        bar = QWidget(); blay = QHBoxLayout(bar)
        blay.setContentsMargins(0,0,0,0)
        self.progress_label = QLabel("Ready")
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(14)
        self.progress_bar.setTextVisible(False)
        blay.addWidget(self.progress_label, 1)
        blay.addWidget(self.progress_bar, 4)
        main_layout.addWidget(bar)

        self.setCentralWidget(central)

    def _on_context_menu(self, pos):
        item = self.table.itemAt(pos)
        if not item:
            return
        menu = QMenu()
        copy_action = menu.addAction("Copy Cell Text")
        action = menu.exec(self.table.viewport().mapToGlobal(pos))
        if action == copy_action:
            QApplication.clipboard().setText(item.text())

    def resizeEvent(self, event):
        super().resizeEvent(event)

    def _restore_state(self):
        if self.cfg.input_folder:
            self.folder_edit.setText(self.cfg.input_folder)
        if self.cfg.db_path:
            try:
                self.db = Database(self.cfg.db_path)
                self.db_edit.setText(self.cfg.db_path)
            except Exception as e:
                QMessageBox.critical(self, "DB Error", f"Error opening database on startup:\n{e}")
                self.db = None
                self.db_edit.clear()
                self.cfg.db_path = "" ; self.cfg.save()
        if self.db:
            self._load_table()

    def _sel_folder(self):
        current_dir = self.cfg.input_folder or os.getcwd()
        fld = QFileDialog.getExistingDirectory(self, "Select EML Folder", current_dir)
        if fld:
            self.cfg.input_folder = fld; self.cfg.save()
            self.folder_edit.setText(fld)

    def _sel_db(self):
        current_path = self.cfg.db_path or os.path.join(os.getcwd(), "tenderbot.db")
        p, _ = QFileDialog.getSaveFileName(
            self, "Select SQLite DB", current_path, "SQLite Files (*.db)"
        )
        if p:
            try:
                if self.db:
                    self.db.close()
                self.db = Database(p)
                self.cfg.db_path = p; self.cfg.save()
                self.db_edit.setText(p)
                self._load_table()
            except Exception as e:
                QMessageBox.critical(self, "DB Error", f"Could not open or initialize database at {p}:\n{e}")
                if self.db: self.db.close() # Ensure it's closed if initialization failed post-connect
                self.db = None
                self.db_edit.clear()
                # self.cfg.db_path = "" ; self.cfg.save() # Optional: clear bad path from config

    def _process_all(self):
        folder = self.folder_edit.text().strip()
        if not folder or not os.path.isdir(folder):
            QMessageBox.warning(self, "Folder Error", "Please select a valid EML folder.")
            return
        if not self.db:
            QMessageBox.warning(self, "Database Error", "Please select or create a database first.")
            return

        self.setCursor(QCursor(Qt.CursorShape.WaitCursor))
        parsed_emails = load_eml_folder(folder)
        total_to_scan = len(parsed_emails)
        self.progress_bar.setRange(0, total_to_scan)
        self.progress_bar.setValue(0)
        self.progress_label.setText(f"Scanning 0 of {total_to_scan}")
        self._new_yes_ids.clear()
        
        actually_classified_count = 0

        for idx, rec_from_parser in enumerate(parsed_emails, 1):
            self.progress_label.setText(f"Checking {idx}/{total_to_scan}: {rec_from_parser.get('subject', '...')[:30]}...")
            QApplication.processEvents()

            existing_email_in_db = self.db.get_email_by_message_id(rec_from_parser["message_id"])
            
            if not existing_email_in_db:
                self.db.insert_email(rec_from_parser)
                existing_email_in_db = self.db.get_email_by_message_id(rec_from_parser["message_id"]) # Fetch after insert

            if existing_email_in_db and not existing_email_in_db.get("decision"):
                self.progress_label.setText(f"Classifying {idx}/{total_to_scan}...")
                QApplication.processEvents()
                try:
                    classify_email_record(existing_email_in_db, self.db)
                    actually_classified_count += 1
                    updated_rec = self.db.get_email_by_message_id(existing_email_in_db["message_id"])
                    if updated_rec and updated_rec.get("decision") == "yes":
                        self._new_yes_ids.add(existing_email_in_db["message_id"])
                except Exception as e:
                    print(f"Error classifying '{rec_from_parser.get('subject', rec_from_parser['message_id'])}': {e}")
            
            self.progress_bar.setValue(idx)
        
        self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
        self._load_table() 
        QMessageBox.information(
            self, "Processing Complete",
            f"Scanned {total_to_scan} emails. {actually_classified_count} were newly classified.\n"
            f"{len(self._new_yes_ids)} new 'YES' matches found during this run."
        )
        self.progress_label.setText("Ready")

    def _load_table(self):
        if not self.db:
            self.table.setRowCount(0)
            self.body_view.clear()
            self.reasons_view.clear()
            self.progress_label.setText("Ready (No DB)")
            return

        self.setCursor(QCursor(Qt.CursorShape.WaitCursor))
        is_sorting_enabled = self.table.isSortingEnabled()
        current_sort_col = self.table.horizontalHeader().sortIndicatorSection()
        current_sort_order = self.table.horizontalHeader().sortIndicatorOrder()
        self.table.setSortingEnabled(False)

        conf_text = self.conf_cb.currentText()
        min_confidence_filter: Optional[float] = None # Type hint for clarity
        if conf_text == ">= 0.5": min_confidence_filter = 0.5
        elif conf_text == ">= 0.7": min_confidence_filter = 0.7
        elif conf_text == ">= 0.9": min_confidence_filter = 0.9

        date_from_filter_str = self.date_from.date().toString("yyyy-MM-dd")
        date_to_filter_str = self.date_to.date().toString("yyyy-MM-dd")

        try:
            rows = self.db.list_emails(
                limit=2000, 
                min_confidence=min_confidence_filter,
                date_from_str=date_from_filter_str,
                date_to_str=date_to_filter_str
            )
        except Exception as e:
            QMessageBox.critical(self, "DB Query Error", f"Failed to load emails from database:\n{e}")
            rows = []
            
        self._current_rows = rows
        self.table.clearContents()
        self.table.setRowCount(len(rows))

        for row_idx, r_dict in enumerate(rows):
            date_str = r_dict.get("date_sent", "")
            display_date = date_str 
            if date_str:
                try: 
                    dt_obj = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                    display_date = dt_obj.strftime("%Y-%m-%d %H:%M")
                except ValueError: pass # Fallback to original string

            date_item = QTableWidgetItem(display_date)
            date_item.setData(Qt.ItemDataRole.UserRole, r_dict["message_id"])
            self.table.setItem(row_idx, 0, date_item)

            self.table.setItem(row_idx, 1, QTableWidgetItem(r_dict.get("from_addr", "")))
            self.table.setItem(row_idx, 2, QTableWidgetItem(r_dict.get("subject", "")))

            decision_str = r_dict.get("decision", "").lower()
            decision_item = QTableWidgetItem(decision_str.capitalize() if decision_str else "")
            if decision_str == "yes": decision_item.setForeground(QColor("lightgreen"))
            elif decision_str == "no": decision_item.setForeground(QColor("salmon"))
            self.table.setItem(row_idx, 3, decision_item)

            conf_val = r_dict.get("confidence")
            conf_str = f"{conf_val:.2f}" if isinstance(conf_val, (float, int)) else ""
            conf_item = QTableWidgetItem(conf_str)
            if isinstance(conf_val, (float, int)):
                conf_item.setData(Qt.ItemDataRole.EditRole, float(conf_val))
            self.table.setItem(row_idx, 4, conf_item)

            full_path = r_dict.get("filename", "")
            file_item = QTableWidgetItem(os.path.basename(full_path) or full_path)
            file_item.setToolTip(full_path)
            self.table.setItem(row_idx, 5, file_item)

        self.table.setSortingEnabled(is_sorting_enabled)
        if is_sorting_enabled and current_sort_col >= 0:
             self.table.sortByColumn(current_sort_col, current_sort_order)
        
        self.body_view.clear()
        self.reasons_view.clear()
        self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
        self.progress_label.setText(f"Loaded {len(rows)} emails matching filters.")

    def _row_selected(self, row, col):
        item_in_first_col = self.table.item(row, 0)
        if not item_in_first_col:
            self.body_view.clear(); self.reasons_view.clear(); return

        selected_message_id = item_in_first_col.data(Qt.ItemDataRole.UserRole)
        if not selected_message_id:
            self.body_view.clear(); self.reasons_view.clear(); return

        selected_record = next((r for r in self._current_rows if r.get("message_id") == selected_message_id), None)
        
        if selected_record:
            self.body_view.setPlainText(selected_record.get("body_text", ""))
            self.reasons_view.setPlainText("\n".join(selected_record.get("reasons") or []))
        else:
            self.body_view.clear(); self.reasons_view.clear()

    def _clear_filters(self):
        self.conf_cb.setCurrentIndex(0)
        self.date_from.setDate(QDate(2000,1,1))
        self.date_to.setDate(QDate.currentDate())
        self._load_table()

    def _export_xlsx(self):
        if not self.db:
            QMessageBox.warning(self, "No Database", "Please select a database first.")
            return

        export_mode_text = self.export_mode.currentText()
        rows_to_export = []

        if export_mode_text == "New Matches":
            if not self._new_yes_ids:
                QMessageBox.information(self, "No New Matches", "No new 'YES' matches from the last processing run to export.")
                return
            for msg_id in self._new_yes_ids:
                record = self.db.get_email_by_message_id(msg_id) 
                if record and record.get("decision", "").lower() == "yes":
                    rows_to_export.append(record)
        elif export_mode_text == "All Matches in View":
            rows_to_export = [r for r in self._current_rows if r.get("decision", "").lower() == "yes"]
            if not rows_to_export:
                 QMessageBox.information(self, "No Matches in View", "No 'YES' matches found in the current filtered view to export.")
                 return
        else: 
            QMessageBox.critical(self, "Error", "Invalid export mode selected.")
            return
        
        if not rows_to_export:
            QMessageBox.information(self, "No Data", f"No records found for '{export_mode_text}' to export.")
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "Save Excel File", os.getcwd(), "Excel Files (*.xlsx)"
        )
        if not path: 
            return
        if not path.lower().endswith(".xlsx"): 
            path += ".xlsx"

        self.setCursor(QCursor(Qt.CursorShape.WaitCursor))
        try:
            wb = Workbook()
            ws = wb.active
            if ws is None:
                ws = wb.create_sheet(title="Tenders")
            else:
                ws.title = "Tenders"
            headers = ["Date", "From", "Subject", "Decision", "Confidence", "File Link", "Reasons"]
            ws.append(headers)

            for r_dict in rows_to_export:
                full_path_str = r_dict.get("filename", "")
                link_display_text = os.path.basename(full_path_str) if full_path_str else "Open File"
                file_uri = Path(full_path_str).as_uri() if full_path_str else ""
                hyperlink_formula = f'=HYPERLINK("{file_uri}","{link_display_text}")' if file_uri else link_display_text
                
                confidence_val = r_dict.get("confidence")
                confidence_display = float(confidence_val) if isinstance(confidence_val, (float, int)) else None 
                
                date_str = r_dict.get("date_sent", "")
                excel_date_value = date_str 
                if date_str:
                    try:
                        dt_obj_aware = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                        excel_date_value = dt_obj_aware.replace(tzinfo=None)
                    except ValueError:
                        print(f"Warning: Could not parse date string '{date_str}' for Excel export. Exporting as string.")
                else: 
                    excel_date_value = None 

                ws.append([
                    excel_date_value, 
                    r_dict.get("from_addr", ""),
                    r_dict.get("subject", ""),
                    r_dict.get("decision", "").capitalize(), 
                    confidence_display,
                    hyperlink_formula,
                    "\n".join(r_dict.get("reasons") or [])
                ])
            
            for col_idx, column_letter in enumerate(map(get_column_letter, range(1, len(headers) + 1)), 1):
                max_len = len(headers[col_idx-1]) 
                current_header = headers[col_idx-1]

                for row_num in range(2, ws.max_row + 1): 
                    cell = ws.cell(row=row_num, column=col_idx)
                    cell_value_str = str(cell.value or "") 
                    
                    text_to_measure = cell_value_str
                    cap_length = 100 # Default cap

                    if current_header == "File Link":
                         # Try to get display text from hyperlink if possible (this is tricky with openpyxl)
                         # For simplicity, use a heuristic based on typical filename lengths
                         link_text_in_cell = cell.value # This might be the formula or just display text
                         if isinstance(link_text_in_cell, str) and "HYPERLINK" in link_text_in_cell.upper():
                             # Heuristic: assume display text part is shorter than formula
                             text_to_measure = os.path.basename(r_dict.get("filename","Open File")) # Approximate
                         elif cell.hyperlink and cell.hyperlink.display is not None: # This might not be set by simple HYPERLINK formula
                             text_to_measure = cell.hyperlink.display
                         cap_length = 40
                    elif current_header == "Reasons": cap_length = 60
                    elif current_header == "Subject": cap_length = 70
                    elif current_header == "Date" and isinstance(cell.value, datetime):
                        text_to_measure = cell.value.strftime("%Y-%m-%d %H:%M")
                    
                    max_len = max(max_len, min(len(text_to_measure), cap_length))
                
                ws.column_dimensions[column_letter].width = max(max_len + 2, 10)


            wb.save(path)
            QMessageBox.information(self, "Export Successful", f"Exported {len(rows_to_export)} records to:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Error", f"Could not export to Excel: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    use_dark_palette = True 
    if use_dark_palette:
        dark = QPalette()
        dark_bg_color = QColor(53, 53, 53)
        text_color = QColor("white")
        base_color = QColor(35, 35, 35) 
        highlight_color = QColor(42, 130, 218)
        highlighted_text_color = QColor(240, 240, 240)
        button_color = QColor(60, 60, 60)

        dark.setColor(QPalette.ColorRole.Window, dark_bg_color)
        dark.setColor(QPalette.ColorRole.WindowText, text_color)
        dark.setColor(QPalette.ColorRole.Base, base_color)
        dark.setColor(QPalette.ColorRole.AlternateBase, QColor(45, 45, 45)) 
        dark.setColor(QPalette.ColorRole.ToolTipBase, base_color)
        dark.setColor(QPalette.ColorRole.ToolTipText, text_color)
        dark.setColor(QPalette.ColorRole.Text, text_color) 
        dark.setColor(QPalette.ColorRole.Dark, QColor(25, 25, 25)) 
        dark.setColor(QPalette.ColorRole.Mid, QColor(40, 40, 40))
        dark.setColor(QPalette.ColorRole.Light, QColor(70, 70, 70)) 

        dark.setColor(QPalette.ColorRole.Button, button_color)
        dark.setColor(QPalette.ColorRole.ButtonText, text_color)
        dark.setColor(QPalette.ColorRole.BrightText, QColor("red"))
        
        dark.setColor(QPalette.ColorRole.Highlight, highlight_color)
        dark.setColor(QPalette.ColorRole.HighlightedText, highlighted_text_color)

        dark.setColor(QPalette.ColorRole.Link, highlight_color)
        dark.setColor(QPalette.ColorRole.LinkVisited, QColor(128, 0, 128)) 

        disabled_text_color = QColor(128, 128, 128)
        dark.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, disabled_text_color)
        dark.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, disabled_text_color)
        dark.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, disabled_text_color)
        dark.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Base, QColor(40,40,40))

        app.setPalette(dark)
        app.setStyleSheet("""
            QToolTip { 
                color: white; 
                background-color: #2d2d2d; 
                border: 1px solid #454545; 
                border-radius: 3px;
                padding: 2px; /* Add some padding */
            }
            QMenu {
                background-color: #2d2d2d;
                color: white;
                border: 1px solid #454545;
            }
            QMenu::item:selected {
                background-color: #3a70a3; 
            }
            QMenu::separator {
                height: 1px;
                background: #454545;
                margin-left: 5px;
                margin-right: 5px;
            }
            QProgressBar {
                border: 1px solid #454545;
                border-radius: 3px;
                text-align: center; /* If text was visible */
            }
            QProgressBar::chunk {
                background-color: #3a70a3; /* Similar to highlight */
                width: 10px; /* Or some other value */
                margin: 0.5px;
            }
        """)

    win = MainWindow()
    win.resize(1100, 800)
    win.show()
    sys.exit(app.exec())