#!/bin/sh
# Recrée une petite bibliothèque de test (copie de quelques albums réels) dans C:\Temp\nrtest
T=/c/Temp/nrtest
rm -rf "$T/COMICS" "$T/data"; mkdir -p "$T/COMICS/_INBOX" "$T/data" "$T/COMICS/Juan Solo" "$T/COMICS/Blast"
cp "/d/COMICS/Juan Solo/Juan Solo - T01 - Fils de flingue.cbz" "$T/COMICS/Juan Solo/"
cp "/d/COMICS/Blast/"*.cbz "$T/COMICS/Blast/"
