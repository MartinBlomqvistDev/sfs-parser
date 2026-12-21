# Structural parser for consolidated Swedish statute text (SFS) as published by
# riksdagen's open document API. A parsed statute is a list of provisions, each one
# paragraph in one wording, carrying its amending act and the interval in which
# that wording is in force.

from sfs_parser.chapter import Chapter
from sfs_parser.parser import parse_statute
from sfs_parser.provision import Provision
from sfs_parser.statute import Statute

__all__ = ["Chapter", "Provision", "Statute", "parse_statute"]
