@echo off
rem Double-click to open Beacon's dashboard in your browser. Close this window to stop it.
title Beacon
call "%~dp0beacon.cmd" open
if errorlevel 1 pause
