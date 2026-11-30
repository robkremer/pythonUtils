'''
When a program was built: the build stamps it (*stamp()*: a small JSON file,
put in with the program's package data -- eg, by a PyInstaller spec, or the
script that makes a zipapp), and the program reads it back (*builtAt()*): eg,
for its About box (*builtText()*: "Built 2026-11-30 10:04 MST", in the local
time of whoever's looking). A program run from its source has no stamp: it
says so instead ("Running from source").

The time is kept in UTC, so a build made elsewhere (eg, on a CI server) shows
in the reader's own time.

Created on Nov 30, 2026

.. codeauthor:: Rob Kremer <robkremer@me.com>
'''
#################################################################################
# (c) Copyright 2026, Rob Kremer, MIT open source license.                      #
#                                                                               #
# Permission is hereby granted, free of charge, to any person obtaining a copy  #
# of this software and associated documentation files (the "Software"), to deal #
# in the Software without restriction, including without limitation the rights  #
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell     #
# copies of the Software, and to permit persons to whom the Software is         #
# furnished to do so, subject to the following conditions:                      #
#                                                                               #
# The above copyright notice and this permission notice shall be included in all#
# copies or substantial portions of the Software.                               #
#                                                                               #
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR    #
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,      #
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE   #
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER        #
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, #
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE #
# SOFTWARE.                                                                     #
#################################################################################
from __future__ import annotations
import importlib.resources
import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

FILE = "build.json"
"The stamp's file name, in the package (see *stamp()* and *read()*)."

FROM_SOURCE = "Running from source"
"What *builtText()* says when there's no stamp: the program's run from its source."

def stamp(folder:str, name:str=FILE, *, when:Optional[datetime]=None, **extra:Any) -> str:
  '''
  Stamp a build: write *folder*/*name*, a JSON object with the time, in UTC
  (eg: ``{"built": "2026-11-30T17:04:02+00:00"}``), and anything else given.
  Make it part of the package's data in the built program -- eg, in a
  PyInstaller spec, ``datas.append((stamp(workpath), "mypackage"))`` -- not in
  the source: there, the program would show the time of a build it isn't.

  :param folder: Where to write it (made if it isn't there): eg, the build's own work folder.
  :param name: Its name.
  :param when: The build's time (now, if it's not given; a time without a zone is taken as local time).
  :param extra: Anything else to note (eg: ``commit="cb4794c"``): it must be JSON-serializable.
  :returns: The file's path.
  '''
  when = (when or datetime.now(timezone.utc)).astimezone(timezone.utc)
  os.makedirs(folder, exist_ok=True)
  path = os.path.join(folder, name)
  with open(path, "w", encoding="utf-8") as f:
    json.dump({"built": when.isoformat(timespec="seconds"), **extra}, f, indent=2)
    f.write("\n")
  return path

def read(package:str, name:str=FILE) -> Optional[dict[str, Any]]:
  '''
  :param package: The package the stamp is in (eg: "sn").
  :param name: Its name.
  :returns: The build's stamp (see *stamp()*), read as package data (so the
    same way from a folder, a zipapp or a PyInstaller app); None if there's
    none -- the program's run from its source -- or it can't be read.
  '''
  try:
    data = importlib.resources.files(package).joinpath(name).read_bytes()
  except (ImportError, OSError, TypeError, ValueError): # (FileNotFoundError, NotADirectoryError, ...; and a namespace package or a missing one)
    return None
  try:
    info = json.loads(data)
  except ValueError:
    return None
  return info if isinstance(info, dict) else None

def builtAt(package:str, name:str=FILE) -> Optional[datetime]:
  '''
  :param package: The package the stamp is in (eg: "sn").
  :param name: Its name.
  :returns: When the program was built (in UTC), if it was stamped (see *stamp()*).
  '''
  info = read(package, name)
  try:
    when = datetime.fromisoformat(info["built"]) if info else None
  except (KeyError, TypeError, ValueError):
    return None
  if when is not None and when.tzinfo is None:
    when = when.replace(tzinfo=timezone.utc)
  return when

def timeText(when:datetime) -> str:
  '''
  :param when: A time (one without a zone is taken as UTC).
  :returns: It in the local time, to the minute, with the zone: eg,
    "2026-11-30 10:04 MST". The zone is its abbreviation where there's a short
    one, else its offset from UTC (eg: "UTC-07:00": Windows names zones in full,
    eg "Mountain Standard Time"; or "UTC-03", for a zone that has no abbreviation).
  '''
  if when.tzinfo is None:
    when = when.replace(tzinfo=timezone.utc)
  local = when.astimezone()
  zone = local.tzname() or ""
  if zone[:1] in ("+", "-"): # (a zone with no abbreviation, in the tz database: eg, "-03")
    zone = "UTC" + zone
  elif not zone or " " in zone or len(zone) > 6:
    offset = int((local.utcoffset() or timedelta(0)).total_seconds() // 60)
    sign = "-" if offset < 0 else "+"
    zone = f"UTC{sign}{abs(offset) // 60:02d}:{abs(offset) % 60:02d}"
  return f"{local:%Y-%m-%d %H:%M} {zone}"

def builtText(package:str, name:str=FILE, *, fromSource:str=FROM_SOURCE) -> str:
  '''
  :param package: The package the stamp is in (eg: "sn").
  :param name: Its name.
  :param fromSource: What to say if there's no stamp.
  :returns: When the program was built, to show (eg, in its About box):
    "Built 2026-11-30 10:04 MST" (see *timeText()*); or *fromSource*, if it
    wasn't stamped.
  '''
  when = builtAt(package, name)
  return f"Built {timeText(when)}" if when is not None else fromSource
