#!/usr/bin/env python3
"""
複数ファイル選択・一括変換のテスト

GUIを実際に表示せず（root.withdraw）、ダイアログのみモックして検証する。
"""
import os
import tempfile
import unittest
from unittest.mock import patch

import tkinter as tk
from PIL import Image

from image_converter import ImageConverterApp


class TestMultiFileConversion(unittest.TestCase):
    def setUp(self):
        """テスト用アプリと一時画像を用意する"""
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = ImageConverterApp(self.root)

        self.temp_dir = tempfile.TemporaryDirectory()
        self.inputs = []
        for index, color in enumerate(["red", "green", "blue"]):
            path = os.path.join(self.temp_dir.name, f"input_{index}.png")
            Image.new("RGB", (20, 20), color=color).save(path, "PNG")
            self.inputs.append(path)

        self.app.format_var.set("jpg")

    def tearDown(self):
        """アプリと一時ファイルを片付ける"""
        try:
            self.app.quit_app()
        except Exception:
            pass
        self.temp_dir.cleanup()

    def select(self, paths):
        """入力ファイル選択ダイアログをモックして選択操作を実行する"""
        with patch("tkinter.filedialog.askopenfilenames", return_value=tuple(paths)):
            self.app.select_input_file()

    def expected_output(self, input_path):
        return f"{os.path.splitext(input_path)[0]}.jpg"

    def assert_jpeg(self, path):
        """出力ファイルがJPEGとして読み込めることを確認する"""
        with Image.open(path) as img:
            self.assertEqual(img.format, "JPEG")

    @patch("tkinter.filedialog.askopenfilenames", return_value=())
    def test_cancel_keeps_previous_selection(self, mock_dialog):
        """キャンセル時は直前の選択状態を維持する"""
        self.select(self.inputs)
        self.select([])

        self.assertEqual(self.app.input_files, self.inputs)
        self.assertEqual(self.app.input_file, self.inputs[0])

    def test_select_multiple_files(self):
        """複数選択時に一覧・ラベル・出力先ボタンの状態が切り替わる"""
        self.select(self.inputs)

        self.assertEqual(self.app.input_files, self.inputs)
        self.assertEqual(self.app.input_file, self.inputs[0])
        self.assertEqual(self.app.input_file_ext, "png")
        self.assertIn("3 ファイルを選択中", self.app.input_label.cget("text"))
        self.assertEqual(str(self.app.output_btn["state"]), "disabled")
        self.assertEqual(
            self.app.output_label.cget("text"), "自動(各入力ファイルと同じ場所)")
        self.assertEqual(self.app.output_file, "")

    def test_select_single_file_restores_output_button(self):
        """複数選択のあとに単一選択すると出力先指定が再び有効になる"""
        self.select(self.inputs)
        self.select(self.inputs[:1])

        self.assertEqual(self.app.input_files, self.inputs[:1])
        self.assertEqual(str(self.app.output_btn["state"]), "normal")
        self.assertEqual(
            self.app.output_label.cget("text"), "自動(入力ディレクトリと同じ)")
        self.assertEqual(self.app.input_label.cget("text"), self.inputs[0])

    @patch("tkinter.messagebox.askyesno")
    @patch("tkinter.messagebox.showinfo")
    def test_convert_multiple_creates_each_output(self, mock_info, mock_askyesno):
        """複数ファイルがそれぞれ同名・同ディレクトリへ変換される"""
        self.select(self.inputs)
        self.app.convert_image()

        for input_path in self.inputs:
            output_path = self.expected_output(input_path)
            self.assertTrue(os.path.exists(output_path), output_path)
            self.assert_jpeg(output_path)

        mock_askyesno.assert_not_called()
        self.assertEqual(mock_info.call_count, 1)
        self.assertEqual(self.app.status_var.get(), "変換完了")

    @patch("tkinter.messagebox.askyesno")
    @patch("tkinter.messagebox.showinfo")
    def test_convert_multiple_cancelled_overwrite(self, mock_info, mock_askyesno):
        """既存出力の上書きをキャンセルしたら1件も変換しない"""
        before = {}
        for input_path in self.inputs:
            output_path = self.expected_output(input_path)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write("existing")
            before[output_path] = os.path.getmtime(output_path)

        mock_askyesno.return_value = False
        self.select(self.inputs)
        self.app.convert_image()

        mock_askyesno.assert_called_once()
        args, kwargs = mock_askyesno.call_args
        self.assertEqual(args[0], "警告")
        self.assertIn("3 件のファイルが既に存在します", args[1])
        self.assertEqual(kwargs.get("icon"), "warning")
        self.assertEqual(self.app.status_var.get(), "保存をキャンセルしました")

        for output_path, mtime in before.items():
            self.assertEqual(os.path.getmtime(output_path), mtime)
            with open(output_path, encoding="utf-8") as f:
                self.assertEqual(f.read(), "existing")

    @patch("tkinter.messagebox.askyesno")
    @patch("tkinter.messagebox.showinfo")
    def test_convert_multiple_confirmed_overwrite(self, mock_info, mock_askyesno):
        """上書き確認を承諾すると既存出力が変換結果で置き換わる"""
        for input_path in self.inputs:
            with open(self.expected_output(input_path), "w", encoding="utf-8") as f:
                f.write("existing")

        mock_askyesno.return_value = True
        self.select(self.inputs)
        self.app.convert_image()

        for input_path in self.inputs:
            output_path = self.expected_output(input_path)
            self.assert_jpeg(output_path)

        self.assertEqual(self.app.status_var.get(), "変換完了")

    @patch("tkinter.messagebox.showerror")
    @patch("tkinter.messagebox.showinfo")
    def test_convert_multiple_partial_failure(self, mock_info, mock_error):
        """読み込めないファイルがあっても残りは変換し、失敗をまとめて報告する"""
        missing = os.path.join(self.temp_dir.name, "missing.png")
        self.select([self.inputs[0], missing, self.inputs[1]])
        self.app.convert_image()

        self.assertTrue(os.path.exists(self.expected_output(self.inputs[0])))
        self.assertTrue(os.path.exists(self.expected_output(self.inputs[1])))
        self.assertFalse(os.path.exists(self.expected_output(missing)))

        mock_error.assert_called_once()
        self.assertIn("1 件の変換に失敗", mock_error.call_args[0][1])
        self.assertIn("missing.png", mock_error.call_args[0][1])
        self.assertIn("一部失敗", self.app.status_var.get())

    @patch("tkinter.messagebox.showinfo")
    def test_select_output_file_rejected_for_multiple(self, mock_info):
        """複数選択時は出力先ダイアログを開かず、自動保存である旨を伝える"""
        self.select(self.inputs)

        with patch("tkinter.filedialog.asksaveasfilename") as mock_save:
            self.app.select_output_file()
            mock_save.assert_not_called()

        mock_info.assert_called_once()


if __name__ == "__main__":
    unittest.main()
