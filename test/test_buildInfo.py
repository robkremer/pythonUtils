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
'''
*util.buildInfo*: a build's stamp is written, read back as package data (from
a folder or a zip file), and shown in local time; a program with no stamp
(run from its source) says so.

Created on Nov 30, 2026

.. codeauthor:: Rob Kremer <robkremer@me.com>
'''
import json
import os
import sys
import tempfile
import time
import unittest
import zipfile
from datetime import datetime, timedelta, timezone
from unittest import mock
from util import buildInfo

class TestBuildInfo(unittest.TestCase):

  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.addCleanup(self.tmp.cleanup)
    self.addCleanup(lambda: [sys.modules.pop(m) for m in list(sys.modules) if m.split(".")[0] == "stamped"])
    self.addCleanup(sys.path.remove, self.tmp.name)
    sys.path.insert(0, self.tmp.name)

  def package(self, name:str="stamped") -> str:
    ':returns: A new package\'s folder, in the temporary folder (on the path).'
    folder = os.path.join(self.tmp.name, name)
    os.makedirs(folder)
    open(os.path.join(folder, "__init__.py"), "w").close()
    return folder

  def test0100stamp(self):
    'A stamp is the time in UTC, to the second, and anything else given; its folder is made if need be.'
    when = datetime(2026, 11, 30, 3, 4, 5, 678, tzinfo=timezone(timedelta(hours=-7)))
    path = buildInfo.stamp(os.path.join(self.tmp.name, "a", "b"), when=when, commit="abc")
    self.assertEqual(path, os.path.join(self.tmp.name, "a", "b", buildInfo.FILE))
    with open(path, encoding="utf-8") as f:
      self.assertEqual(json.load(f), {"built": "2026-11-30T10:04:05+00:00", "commit": "abc"})

  def test0200stampNow(self):
    'With no time given, the stamp is now.'
    before = datetime.now(timezone.utc).replace(microsecond=0)
    buildInfo.stamp(self.package())
    after = datetime.now(timezone.utc)
    when = buildInfo.builtAt("stamped")
    assert when is not None
    self.assertTrue(before <= when <= after, (before, when, after))

  def test0300readFromFolder(self):
    'A stamp in a package\'s folder is read back.'
    when = datetime(2026, 11, 30, 10, 4, tzinfo=timezone.utc)
    buildInfo.stamp(self.package(), when=when, version="1.2")
    self.assertEqual(buildInfo.read("stamped"), {"built": "2026-11-30T10:04:00+00:00", "version": "1.2"})
    self.assertEqual(buildInfo.builtAt("stamped"), when)

  def test0400readFromZip(self):
    'A stamp in a package in a zip file (eg: a zipapp\'s .pyz) is read back.'
    stamp = buildInfo.stamp(os.path.join(self.tmp.name, "stage"), when=datetime(2026, 1, 2, 3, 4, tzinfo=timezone.utc))
    archive = os.path.join(self.tmp.name, "app.pyz")
    with zipfile.ZipFile(archive, "w") as z:
      z.writestr("stampedzip/__init__.py", "")
      z.write(stamp, f"stampedzip/{buildInfo.FILE}")
    sys.path.insert(0, archive)
    self.addCleanup(sys.path.remove, archive)
    self.addCleanup(sys.modules.pop, "stampedzip", None)
    self.assertEqual(buildInfo.builtAt("stampedzip"), datetime(2026, 1, 2, 3, 4, tzinfo=timezone.utc))

  def test0500noStamp(self):
    'A package with no stamp (eg: run from its source), or a bad one, or no such package, has no build time; it says it\'s from source.'
    folder = self.package()
    self.assertIsNone(buildInfo.read("stamped"))
    self.assertIsNone(buildInfo.builtAt("stamped"))
    self.assertEqual(buildInfo.builtText("stamped"), buildInfo.FROM_SOURCE)
    self.assertEqual(buildInfo.builtText("stamped", fromSource="from source"), "from source")
    self.assertIsNone(buildInfo.builtAt("no_such_package_xyz"))
    for bad in ("not json", "[1, 2]", '{"built": "yesterday"}', '{"other": 1}', '{"built": 5}'):
      with open(os.path.join(folder, buildInfo.FILE), "w", encoding="utf-8") as f:
        f.write(bad)
      self.assertIsNone(buildInfo.builtAt("stamped"), bad)
      self.assertEqual(buildInfo.builtText("stamped"), buildInfo.FROM_SOURCE, bad)

  def test0600noZoneIsUTC(self):
    'A stamped time without a zone is taken as UTC.'
    with open(os.path.join(self.package(), buildInfo.FILE), "w", encoding="utf-8") as f:
      f.write('{"built": "2026-11-30T10:04:00"}')
    self.assertEqual(buildInfo.builtAt("stamped"), datetime(2026, 11, 30, 10, 4, tzinfo=timezone.utc))

  @unittest.skipUnless(hasattr(time, "tzset"), "needs time.tzset() (not on Windows)")
  def test0700localTime(self):
    'The time is shown in the local time, to the minute, with the zone\'s abbreviation (or its offset from UTC, if that\'s all it has).'
    when = datetime(2026, 11, 30, 10, 4, 59, tzinfo=timezone.utc)
    buildInfo.stamp(self.package(), when=when)
    self.addCleanup(time.tzset)
    for tz, expected in (("MST7MDT,M3.2.0,M11.1.0", "2026-11-30 03:04 MST"), ("UTC0", "2026-11-30 10:04 UTC"),
                         ("<-03>3", "2026-11-30 07:04 UTC-03"), ("<+0530>-5:30", "2026-11-30 15:34 UTC+0530")):
      with mock.patch.dict(os.environ, {"TZ": tz}):
        time.tzset()
        self.assertEqual(buildInfo.timeText(when), expected, tz)
        self.assertEqual(buildInfo.builtText("stamped"), f"Built {expected}", tz)
    time.tzset()

  def test0800longZoneNames(self):
    'A zone with a long name (as Windows has: eg, "Mountain Standard Time") is shown as its offset from UTC.'
    class Local(datetime):
      def astimezone(self, tz=None): #type: ignore[override]
        return datetime.astimezone(self, tz or timezone(timedelta(hours=-7), "Mountain Standard Time"))
    self.assertEqual(buildInfo.timeText(Local(2026, 11, 30, 10, 4, tzinfo=timezone.utc)), "2026-11-30 03:04 UTC-07:00")
    class Unnamed(datetime):
      def astimezone(self, tz=None): #type: ignore[override]
        return datetime.astimezone(self, tz or timezone(timedelta(hours=5, minutes=45), ""))
    self.assertEqual(buildInfo.timeText(Unnamed(2026, 11, 30, 10, 4, tzinfo=timezone.utc)), "2026-11-30 15:49 UTC+05:45")

if __name__ == "__main__":
  unittest.main()
