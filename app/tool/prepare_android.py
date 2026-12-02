#!/usr/bin/env python3
"""Patch idempotent du projet Android généré par `flutter create`.

Applique : plugin google-services, minSdk 23, desugaring (flutter_local_notifications),
permissions INTERNET et POST_NOTIFICATIONS, copie de google-services.json.
Échoue explicitement si un motif attendu est introuvable (le modèle Flutter a changé) :
mieux vaut une CI rouge qu'un APK sans notifications.

Usage : python3 tool/prepare_android.py android
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

GMS_VERSION = "4.4.2"
DESUGAR = 'coreLibraryDesugaring("com.android.tools:desugar_jdk_libs:2.1.4")'


def fail(msg: str) -> None:
    raise SystemExit(f"prepare_android: {msg}")


def read_one(directory: Path, names: list[str]) -> Path:
    for name in names:
        path = directory / name
        if path.exists():
            return path
    fail(f"aucun de {names} dans {directory}")


def patch_settings(android: Path) -> None:
    path = read_one(android, ["settings.gradle.kts"])
    text = path.read_text()
    if "com.google.gms.google-services" in text:
        return
    new, n = re.subn(
        r'(\n(\s*)id\("com\.android\.application"\) version "[^"]+" apply false)',
        r'\1\n\2id("com.google.gms.google-services") version "%s" apply false' % GMS_VERSION,
        text,
        count=1,
    )
    if n != 1:
        fail("plugin com.android.application introuvable dans settings.gradle.kts")
    path.write_text(new)


def patch_app_gradle(android: Path) -> None:
    path = read_one(android / "app", ["build.gradle.kts"])
    text = path.read_text()

    if "com.google.gms.google-services" not in text:
        text, n = re.subn(
            r'(\n(\s*)id\("dev\.flutter\.flutter-gradle-plugin"\))',
            r'\1\n\2id("com.google.gms.google-services")',
            text,
            count=1,
        )
        if n != 1:
            fail("plugin flutter-gradle-plugin introuvable dans app/build.gradle.kts")

    if "minSdk = 23" not in text:
        text, n = re.subn(r"minSdk\s*=\s*flutter\.minSdkVersion", "minSdk = 23", text, count=1)
        if n != 1:
            fail("minSdk = flutter.minSdkVersion introuvable")

    if "isCoreLibraryDesugaringEnabled" not in text:
        text, n = re.subn(
            r"(compileOptions\s*\{)",
            r"\1\n        isCoreLibraryDesugaringEnabled = true",
            text,
            count=1,
        )
        if n != 1:
            fail("bloc compileOptions introuvable")

    if "coreLibraryDesugaring(" not in text:
        if re.search(r"^dependencies\s*\{", text, flags=re.M):
            text = re.sub(r"(^dependencies\s*\{)", r"\1\n    %s" % DESUGAR, text, count=1, flags=re.M)
        else:
            text += "\ndependencies {\n    %s\n}\n" % DESUGAR
    path.write_text(text)


def patch_manifest(android: Path) -> None:
    path = android / "app" / "src" / "main" / "AndroidManifest.xml"
    if not path.exists():
        fail(f"{path} introuvable")
    text = path.read_text()
    perms = [
        "android.permission.INTERNET",
        "android.permission.POST_NOTIFICATIONS",
    ]
    missing = [p for p in perms if p not in text]
    if not missing:
        return
    lines = "".join(f'    <uses-permission android:name="{p}"/>\n' for p in missing)
    new, n = re.subn(r"(\s*)<application", lambda m: f"\n{lines}{m.group(1)}<application", text, count=1)
    if n != 1:
        fail("balise <application> introuvable dans AndroidManifest.xml")
    path.write_text(new)


def copy_google_services(android: Path) -> None:
    src = android.parent / "google-services.json"
    if not src.exists():
        fail("app/google-services.json manquant")
    shutil.copy(src, android / "app" / "google-services.json")


def main(argv: list[str]) -> None:
    if len(argv) != 2:
        fail("usage : prepare_android.py <dossier android>")
    android = Path(argv[1]).resolve()
    patch_settings(android)
    patch_app_gradle(android)
    patch_manifest(android)
    copy_google_services(android)
    print("prepare_android: ok")


if __name__ == "__main__":
    main(sys.argv)
