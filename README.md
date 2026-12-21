# DevLauncher

[English](README.en.md)

[![Windows 版をダウンロード (.exe)](https://img.shields.io/badge/Windows_x64-Download_.exe-0969DA?style=for-the-badge)](https://github.com/isisi007/DevLauncher/releases/latest/download/DevLauncher.exe)

[SHA-256 を確認](https://github.com/isisi007/DevLauncher/releases/latest/download/SHA256SUMS.txt)

DevLauncher.exe をダブルクリックして起動します。Python は不要です。書き込み可能なフォルダーに保存してください。更新時は同じ場所の data フォルダーを残してください。 EXE は未署名です。

[ZIP 版はこちら](https://github.com/isisi007/DevLauncher/releases/latest)

ZIPをすべて展開し、書き込み可能なフォルダーで DevLauncher.exe を開きます。Python は不要です。EXE は未署名です。更新前に DB をバックアップし、EXE と同じ場所の data フォルダーを残してください。

![架空のプロジェクトを使った操作画面](demo.png)

Windows 11 用のプロジェクト管理ツールです。Python 3.11 以上と Tkinter を使用します。追加パッケージは不要です。

## 使い方

1. Launch.bat をダブルクリックします。ターミナルからはアプリのフォルダーで `py -3 devlauncher.py` または `python devlauncher.py` を実行します。
2. 「+ プロジェクトを追加」でフォルダーを登録します。名前、説明、タグ、パスで検索できます。
3. 星印でお気に入りを切り替えます。進捗はスライダーで変更して「適用」を押します。
4. 「編集」で登録情報を変更できます。フォルダーを移動した場合は「パス」で新しい場所を指定します。登録を削除してもフォルダーは残ります。

## 外部ツール

一覧をダブルクリックするとエクスプローラーが開きます。PowerShell はプロジェクトのフォルダーで起動します。VS Code には PATH 上の code が必要です。README は直下の README.md、README.txt、README.rst などを UTF-8 で表示します。

Git が PATH にある場合、選択時にブランチと変更件数を取得します。Git を追加した後はアプリを再起動してください。

## コマンドと履歴

「+ コマンドを追加」で Windows の CMD 用コマンドを登録します。実行前にプロジェクト名、作業フォルダー、コマンドを確認してください。ネットワーク共有はドライブ文字を割り当ててから登録してください。

「よく使うコマンド」は全プロジェクトで共有します。先に実行先のプロジェクトを選択してください。プロジェクトで実行したコマンドは自動で履歴にコピーされます。手動追加や「編集」「—」による変更・削除も可能です。元のコマンドを編集したりプロジェクトを削除したりしても、共有履歴は残ります。

回数はプロセスを起動した回数です。処理の成功は保証されません。履歴とバックアップは暗号化されないため、パスワードや API キーを入力しないでください。

## バックアップと復元

登録内容は data/devlauncher.db に保存されます。「DB バックアップ」で新しいファイル名を指定してください。プロジェクト本体は含まれません。

復元時はすべての DevLauncher を終了し、現在の data フォルダーを別の場所に保管してください。空の data フォルダーを作り、バックアップを devlauncher.db という名前でコピーして再起動します。

## 回帰テスト

アプリのフォルダーで `py -3 -m unittest -v test_devlauncher` を実行します。テスト専用の一時 DB を使用します。

## 利用上の注意

登録コマンドは現在のユーザー権限で実行されます。信頼できないバックアップを復元せず、実行前にコマンドと作業先を確認してください。同時編集は避けてください。
