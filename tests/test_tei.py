"""Tests for the TEI files of Whose Merrick? Run from the Project folder with:  pytest"""

from lxml import etree

TEI = '{http://www.tei-c.org/ns/1.0}'
XML_ID = '{http://www.w3.org/XML/1998/namespace}id'
FILES = ['tei/pamphlet.xml', 'tei/memoir.xml', 'tei/links.xml']


def test_files_are_valid():
    schema = etree.RelaxNG(etree.parse('tests/tei_all.rng'))
    for name in FILES:
        tree = etree.parse(name)
        assert schema.validate(tree), f'{name}: {schema.error_log.last_error}'


def test_every_line_points_to_a_zone():
    for name in ['tei/pamphlet.xml', 'tei/memoir.xml']:
        tree = etree.parse(name)
        zones = {z.get(XML_ID) for z in tree.iter(TEI + 'zone')}
        for lb in tree.iter(TEI + 'lb'):
            assert lb.get('facs')[1:] in zones, f'{name}: line {lb.get("n")} has no zone'


def test_every_id_is_used_once():
    for name in FILES:
        ids = [el.get(XML_ID) for el in etree.parse(name).iter() if el.get(XML_ID)]
        assert len(ids) == len(set(ids)), f'{name}: an xml:id is used twice'


def test_every_link_points_to_a_passage():
    ids = {}
    for name in ['pamphlet.xml', 'memoir.xml']:
        tree = etree.parse('tei/' + name)
        ids[name] = {el.get(XML_ID) for el in tree.iter() if el.get(XML_ID)}
    links = etree.parse('tei/links.xml')
    for el in links.iter(TEI + 'link', TEI + 'ptr'):
        for target in el.get('target').split():
            file, passage = target.split('#')
            assert passage in ids[file], f'{target} points to nothing'
