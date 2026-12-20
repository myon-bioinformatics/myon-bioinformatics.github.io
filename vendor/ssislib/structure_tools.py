"""Bounded PDB/mmCIF atom-site subsets and geometry-based contact candidates."""
import hashlib, heapq, itertools, math, re
from collections import Counter, defaultdict; from dataclasses import asdict, dataclass

from ssislib.centroid import centroid as point_centroid
from ssislib.result_summary import integer


@dataclass(frozen=True)
class Atom:
    id: str
    name: str
    element: str
    residue: str
    chain: str
    residue_id: str
    model: str
    altloc: str
    x: float
    y: float
    z: float
    hetero: bool = False

    @property
    def residue_key(self):
        return self.model, self.chain, self.residue_id, self.residue


def _tokens(text):
    """CIF1 data tokens: quotes terminate at whitespace, semicolon blocks at col 1."""
    lines=iter(text.splitlines())
    for line in lines:
        if line.startswith(';'):
            block=[line[1:]]
            for continuation in lines:
                if continuation.startswith(';'):
                    if continuation[1:].strip(): raise ValueError('text after CIF multiline terminator')
                    break
                block.append(continuation)
            else:
                raise ValueError('unterminated CIF multiline value')
            yield '\n'.join(block), True
            continue
        index=0
        while index<len(line):
            if line[index].isspace(): index+=1;continue
            if line[index]=='#': break
            start=index
            if line[index] in ('"', "'"):
                quote=line[index];index+=1;start=index
                while index<len(line) and not (line[index]==quote and (index+1==len(line) or line[index+1].isspace())):
                    index+=1
                if index==len(line): raise ValueError('unterminated CIF quoted value')
                yield line[start:index],True
                index+=1
            else:
                while index<len(line) and not line[index].isspace(): index+=1
                yield line[start:index],False


def _cif_rows(text, categories=('_atom_site.',)):
    tokens=iter(_tokens(text));pending=None;blocks=0
    while True:
        token=pending if pending is not None else next(tokens,None)
        pending=None
        if token is None: return
        value,quoted=token
        if not quoted and value.lower().startswith('data_'):
            blocks+=1
            if blocks>1: raise ValueError('mmCIF subset supports a single data block')
        elif not quoted and value=='loop_':
            names=[]
            token=next(tokens,None)
            while token is not None and not token[1] and token[0].startswith('_'):
                names.append(token[0]);token=next(tokens,None)
            if not names or len(set(names))!=len(names): raise ValueError('invalid CIF loop fields')
            category=next((prefix for prefix in categories if any(name.startswith(prefix) for name in names)), None)
            if category and not all(name.startswith(category) for name in names): raise ValueError('mixed selected CIF loop')
            row=[]
            while token is not None:
                value,quoted=token
                boundary=not quoted and (value.startswith('_') or value in ('loop_','stop_','global_') or value.startswith(('data_','save_')))
                if boundary:
                    if row: raise ValueError('incomplete CIF loop row')
                    pending=token;break
                row.append(value)
                if len(row)==len(names):
                    if category: yield dict(zip(names,row))
                    row=[]
                token=next(tokens,None)
            if row: raise ValueError('incomplete CIF loop row')
        elif not quoted and value.startswith('_'):
            token=next(tokens,None)
            if token is None or (not token[1] and token[0].startswith('_')):
                raise ValueError('missing CIF scalar value')
        elif not quoted and value.startswith(('save_','global_')):
            raise ValueError('CIF save/global frames unsupported')


_PDB_CONNECTIONS = ('SSBOND', 'LINK', 'CONECT')
_CIF_CONNECTIONS = ('_struct_conn.', '_struct_conn_type.')


def _pdb_connection(number, line, record):
    return {'record': record, 'line': number, 'raw': line}


def _cif_connection(row):
    return {'record': next(iter(row)).split('.', 1)[0], 'fields': row}


def _connection_end(fields, partner, atoms):
    """Resolve one _struct_conn partner to its deposited atom, or None.

    Auth and label identifiers are both accepted because parse_structure keeps
    the auth spelling; a partner resolves only when exactly one atom matches
    every deposited identifier, so ambiguous or absent ends stay unresolved
    instead of being guessed. Symmetry mates are not reconstructed.
    """
    def deposited(*names):
        for name in names:
            value = fields.get(f'_struct_conn.{partner}_{name}')
            if value not in (None, '', '.', '?'):
                return value
        return None
    chain = {value for value in (deposited('auth_asym_id'), deposited('label_asym_id')) if value}
    residue = {value for value in (deposited('auth_comp_id'), deposited('label_comp_id')) if value}
    seq = {value for value in (deposited('auth_seq_id'), deposited('label_seq_id')) if value}
    name = deposited('label_atom_id')
    altloc = fields.get(f'_struct_conn.pdbx_{partner}_label_alt_id')
    ins_code = fields.get(f'_struct_conn.pdbx_{partner}_PDB_ins_code')
    if ins_code not in (None, '', '.', '?'):
        seq |= {value + ins_code for value in seq}
    if not chain or not residue or not seq or not name:
        return None
    matches = [atom for atom in atoms
               if atom.chain in chain and atom.residue in residue and atom.name == name
               and atom.residue_id in seq
               and (altloc in (None, '', '.', '?') or atom.altloc == altloc)]
    return asdict(matches[0]) if len(matches) == 1 else None


def _connection_report(records, *, format, source_sha256, atoms=()):
    for record in records:
        if record['record'] == '_struct_conn':
            record['ends'] = [_connection_end(record['fields'], partner, atoms)
                              for partner in ('ptnr1', 'ptnr2')]
    return {'schema': 'structure-deposited-connections/1', 'format': format,
            'source_sha256': source_sha256,
            'record_counts': dict(sorted(Counter(record['record'] for record in records).items())),
            'records': records,
            'interpretation': 'deposited annotations only; not proof of bond chemistry or a geometry measurement'}


def parse_structure(text, *, format='cif', max_atoms=20000):
    return _parse_structure(text, format=format, max_atoms=max_atoms)


def _parse_structure(text, *, format, max_atoms, connections=None):
    integer(max_atoms,'max_atoms',1)
    if format not in ('cif','pdb'): raise ValueError('format must be cif or pdb')
    atoms=[]
    def add(atom):
        if len(atoms)>=max_atoms: raise ValueError('atom limit exceeded')
        if not all(math.isfinite(v) for v in (atom.x,atom.y,atom.z)):
            raise ValueError('nonfinite atom coordinates')
        atoms.append(atom)
    if format=='pdb':
        model='1'
        for number,line in enumerate(text.splitlines(),1):
            if line.startswith('MODEL '):
                model=line[10:14].strip()
                if not model: raise ValueError('empty MODEL number')
            record=line[:6].strip()
            if record not in ('ATOM','HETATM'):
                if connections is not None and record in _PDB_CONNECTIONS:
                    connections.append(_pdb_connection(number, line, record))
                continue
            try:
                if len(line)<54: raise ValueError('short atom line')
                element=line[76:78].strip().upper()
                if not element: raise ValueError('PDB subset requires explicit element column')
                add(Atom(line[6:11].strip(),line[12:16].strip(),element,line[17:20].strip(),
                         line[21:22].strip(),line[22:27].strip(),model,line[16:17].strip(),
                         float(line[30:38]),float(line[38:46]),float(line[46:54]),line.startswith('HETATM')))
            except ValueError as error: raise ValueError(f'PDB line {number}: {error}') from None
    else:
        categories=('_atom_site.',) + (_CIF_CONNECTIONS if connections is not None else ())
        for row in _cif_rows(text, categories):
            if connections is not None and not next(iter(row)).startswith('_atom_site.'):
                connections.append(_cif_connection(row))
                continue
            def get(*names,default=None):
                for name in names:
                    value=row.get('_atom_site.'+name)
                    if value is not None and value not in ('.','?'): return value
                if default is not None: return default
                raise ValueError('missing atom_site '+names[0])
            add(Atom(get('id'),get('auth_atom_id','label_atom_id'),get('type_symbol').upper(),
                     get('auth_comp_id','label_comp_id'),get('auth_asym_id','label_asym_id'),
                     get('auth_seq_id','label_seq_id')+get('pdbx_PDB_ins_code',default=''),
                     get('pdbx_PDB_model_num',default='1'),get('label_alt_id',default=''),
                     float(get('Cartn_x')),float(get('Cartn_y')),float(get('Cartn_z')),get('group_PDB',default='ATOM')=='HETATM'))
    if not atoms: raise ValueError('structure has no supported atomic coordinates')
    return {'schema':'structure-atoms/1','format':format,'source_sha256':hashlib.sha256(text.encode()).hexdigest(),
            'atoms':atoms,'subset':'coordinate atom records only; no full dictionary/biological assembly reconstruction'}


CONTACT_LABELS = ('geometry-contact', 'hydrogen-bond-candidate', 'disulfide-candidate', 'salt-bridge-candidate',
                  'ionic-contact-candidate', 'phosphate-contact-candidate', 'water-contact', 'metal-contact',
                  'metal-coordination-candidate', 'rna-wc-edge-candidate', 'rna-wobble-edge-candidate',
                  'hetero-contact', 'interface-contact')

# Charge-site signs, not atomic partial charges or a protonation calculation.
_RESIDUE_CHARGE_SITES = {('LYS','NZ','N'):1, ('ARG','NE','N'):1, ('ARG','NH1','N'):1,
                         ('ARG','NH2','N'):1, ('ASP','OD1','O'):-1, ('ASP','OD2','O'):-1,
                         ('GLU','OE1','O'):-1, ('GLU','OE2','O'):-1}
# Canonical DNA/RNA component IDs; only nonbridging phosphate O sites.
_NUCLEOTIDES = frozenset(('DA','DC','DG','DT','DI','A','C','G','U','I'))
_PHOSPHATE_O = frozenset(('OP1','OP2','O1P','O2P'))
# RCSB CCD monatomic component identities, including ZN and MN (nominal +2).
_MONATOMIC_IONS = {'NA':1, 'K':1, 'MG':2, 'CA':2, 'ZN':2, 'MN':2, 'CL':-1}
_METALS = frozenset(('ZN','FE','MG','MN','CA','CU','CO','NI','NA','K'))

# Canonical RNA A-U/G-C and G-U wobble heavy-atom contact patterns.
# https://rna.bgsu.edu/rna3dhub/pages/interactions
# These are atom-pair screens, not Leontis-Westhof base-pair assignments.
_RNA_EDGE_PARTNERS = defaultdict(dict)
for _label, _pairs in (
    ('rna-wc-edge-candidate', ((('A','N6'),('U','O4')), (('A','N1'),('U','N3')),
                               (('G','O6'),('C','N4')), (('G','N1'),('C','N3')),
                               (('G','N2'),('C','O2')))),
    ('rna-wobble-edge-candidate', ((('G','O6'),('U','N3')), (('G','N1'),('U','O2')))),
):
    for _left, _right in _pairs:
        _RNA_EDGE_PARTNERS[_left][_right] = _label
        _RNA_EDGE_PARTNERS[_right][_left] = _label


def _charge_site(atom):
    """Return (charge-site proxy, kind), not a physical partial charge."""
    charge = _RESIDUE_CHARGE_SITES.get((atom.residue,atom.name,atom.element))
    if charge is not None:
        return charge,'residue'
    if (not atom.hetero and atom.residue in _NUCLEOTIDES and
            atom.element=='O' and atom.name in _PHOSPHATE_O):
        # Each oxygen marks a negative site; these signs must never be summed.
        return -1,'phosphate'
    if atom.hetero and atom.residue==atom.name==atom.element:
        charge = _MONATOMIC_IONS.get(atom.element)
        if charge is not None:
            return charge,'ion'
    return None


def _select_structure(structure, *, format=None, max_atoms=None, model=None, connections=None):
    if isinstance(structure,str):
        options={'format': 'cif' if format is None else format,
                 'max_atoms': 20000 if max_atoms is None else max_atoms}
        structure=(parse_structure(structure, **options) if connections is None
                   else _parse_structure(structure, connections=connections, **options))
    elif format is not None or max_atoms is not None:
        raise ValueError('format and max_atoms require structure text')
    if model is not None:
        atoms=[atom for atom in structure['atoms'] if atom.model==model]
        if not atoms: raise ValueError('unknown coordinate model: '+str(model))
        structure={**structure,'atoms':atoms}
    return structure


def element_composition(structure, *, format=None, max_atoms=None, model=None):
    """Count explicit coordinate atom records, not inferred atoms or occupancies.

    Like geometry(), accepts parsed structure or PDB/mmCIF text and an optional
    model. Alternative positions and all models count as separate records
    unless a model is selected. No hydrogens are inferred.
    """
    selected = _select_structure(structure, format=format, max_atoms=max_atoms, model=model)
    counts = Counter(atom.element.upper() for atom in selected['atoms'])
    return {'schema': 'structure-element-composition/1',
            'atom_count': sum(counts.values()), 'element_counts': dict(sorted(counts.items())),
            'model': model, 'source_sha256': selected['source_sha256']}


def geometry(structure, *, cutoff=4.0, top=100, max_contacts=100000, distance_bin=None, labels=None, bin_index=None,
             format=None, max_atoms=None, model=None):
    """Contact candidates within ``cutoff``; ``distance_bin`` (angstrom) adds ``distance_histogram``: every contact, before ``top``.

    ``counts[i]`` holds the contacts with ``i*bin <= d < (i+1)*bin``; the last bin also holds ``d == cutoff``.
    ``labels`` (from CONTACT_LABELS) lists only contacts carrying one of them (shortest first, then ``top``); the counts,
    ``contact_types``, interfaces and histogram still cover every contact. ``bin_index`` (with ``distance_bin``) lists only
    the contacts histogram bin ``bin_index`` counts, so ``listed_contacts == counts[bin_index]`` (when ``labels`` is unset).
    Accept source text (PDB/mmCIF) or already parsed coordinates; ``model`` selects one coordinate model.
    Salt bridges use standard residue charge-site proxies within 4 Å. Ionic contacts use the same
    distance limit with a recognized monatomic ion or canonical nucleic-acid phosphate site.
    Phosphate contacts are a separately filterable subset of those ionic contacts. Metal coordination candidates
    are metal-to-N/O/S distances in (0,3] Å, not established coordination or oxidation states.
    RNA edge candidates require complementary canonical RNA atom sites at 2.4–3.5 Å.
    They identify individual heavy-atom contacts only, without base-plane or H-angle validation.
    """
    structure = _select_structure(structure, format=format, max_atoms=max_atoms, model=model)
    if isinstance(cutoff,bool) or not isinstance(cutoff,(int,float)) or not math.isfinite(cutoff) or not 0<cutoff<=20:
        raise ValueError('cutoff must be finite in (0,20] angstrom')
    integer(top,'top',1);integer(max_contacts,'max_contacts',1)
    if distance_bin is not None:
        if (isinstance(distance_bin,bool) or not isinstance(distance_bin,(int,float)) or not math.isfinite(distance_bin)
                or not 0<distance_bin<=cutoff or math.ceil(round(cutoff/distance_bin,9))>1000):
            raise ValueError('distance_bin must be finite in (0,cutoff] angstrom, at most 1000 bins')
    counts=None if distance_bin is None else [0]*math.ceil(round(cutoff/distance_bin,9))
    wanted=None if labels is None else tuple(labels)
    if bin_index is not None:
        if counts is None: raise ValueError('bin_index needs distance_bin')
        integer(bin_index,'bin_index',0)
        if bin_index>=len(counts): raise ValueError('bin_index beyond the last distance bin')
    if wanted is not None:
        if not wanted or any(label not in CONTACT_LABELS for label in wanted):
            raise ValueError('labels must be a non-empty subset of: ' + ', '.join(CONTACT_LABELS))
    atoms=structure['atoms'];cells=defaultdict(list)
    closest=[];contact_count=listed_count=0;types=Counter();interfaces=Counter();residue_pairs=set()
    hydrogens=defaultdict(list);charge_sites={};metal_sites=set();rna_sites={}
    for index,atom in enumerate(atoms):
        if atom.element=='H':
            hydrogens[atom.residue_key].append(atom)
        site=_charge_site(atom)
        if site is not None: charge_sites[index]=site
        if atom.element in _METALS: metal_sites.add(index)
        rna_site=(atom.residue,atom.name)
        if not atom.hetero and rna_site in _RNA_EDGE_PARTNERS and atom.element==atom.name[:1]:
            rna_sites[index]=rna_site
    def distance(a,b): return math.dist((a.x,a.y,a.z),(b.x,b.y,b.z))
    def hydrogen_angle(donor,acceptor):
        # Deliberately narrow typing: explicit H on N/O, oxygen acceptors only.
        if donor.element not in ('N','O') or acceptor.element!='O': return None
        angles=[]
        for hydrogen in hydrogens.get(donor.residue_key,()):
            if hydrogen.altloc and donor.altloc and hydrogen.altloc!=donor.altloc: continue
            if hydrogen.altloc and acceptor.altloc and hydrogen.altloc!=acceptor.altloc: continue
            dh=distance(donor,hydrogen);ha=distance(hydrogen,acceptor)
            if not 0.5<=dh<=1.3 or not 0<ha<=2.5: continue
            u=(donor.x-hydrogen.x,donor.y-hydrogen.y,donor.z-hydrogen.z)
            v=(acceptor.x-hydrogen.x,acceptor.y-hydrogen.y,acceptor.z-hydrogen.z)
            angle=math.degrees(math.acos(max(-1,min(1,sum(x*y for x,y in zip(u,v))/(dh*ha)))))
            if angle>=120: angles.append(angle)
        return max(angles) if angles else None
    # Reuse the 27 neighboring offsets rather than allocate generators and tuples
    # for every atom. Keep itertools.product order: it defines contact tie order.
    offsets=tuple(itertools.product((-1,0,1),repeat=3))
    for i,a in enumerate(atoms):
        site_a=charge_sites.get(i);metal_a=i in metal_sites
        rna_partners=_RNA_EDGE_PARTNERS.get(rna_sites.get(i))
        cx,cy,cz=(math.floor(v/cutoff) for v in (a.x,a.y,a.z))
        for dx,dy,dz in offsets:
            for j in cells.get((a.model,cx+dx,cy+dy,cz+dz),()):
                b=atoms[j]
                if a.residue_key==b.residue_key or (a.altloc and b.altloc and a.altloc!=b.altloc): continue
                d=distance(a,b)
                if d>cutoff: continue
                if contact_count>=max_contacts: raise ValueError('contact limit exceeded; narrow cutoff/input')
                contact_count+=1
                labels=['geometry-contact']
                angles=[angle for angle in (hydrogen_angle(a,b),hydrogen_angle(b,a)) if angle is not None] if hydrogens and d<=3.5 else []
                if angles: labels.append('hydrogen-bond-candidate')
                if rna_partners and 2.4<=d<=3.5:
                    rna_label=rna_partners.get(rna_sites.get(j))
                    if rna_label is not None: labels.append(rna_label)
                if a.name==b.name=='SG' and a.residue==b.residue=='CYS' and 1.8<=d<=2.3: labels.append('disulfide-candidate')
                if site_a is not None and d<=4.0:
                    site_b=charge_sites.get(j)
                    if site_b is not None and site_a[0]*site_b[0]<0:
                        if site_a[1]==site_b[1]=='residue':
                            labels.append('salt-bridge-candidate')
                        elif d>0:
                            labels.append('ionic-contact-candidate')
                            if 'phosphate' in (site_a[1],site_b[1]):
                                labels.append('phosphate-contact-candidate')
                if a.residue in ('HOH','WAT') or b.residue in ('HOH','WAT'): labels.append('water-contact')
                metal_b=j in metal_sites
                if metal_a or metal_b:
                    labels.append('metal-contact')
                    if 0<d<=3.0 and ((metal_a and b.element in ('N','O','S')) or
                                     (metal_b and a.element in ('N','O','S'))):
                        labels.append('metal-coordination-candidate')
                if a.hetero or b.hetero: labels.append('hetero-contact')
                if a.chain!=b.chain:
                    labels.append('interface-contact');interfaces[tuple(sorted((a.chain,b.chain)))]+=1
                rounded=round(d,6)
                if counts is not None:
                    place=min(len(counts)-1,math.floor(round(rounded/distance_bin,9)));counts[place]+=1
                types.update(labels)
                residue_pairs.add(tuple(sorted((a.residue_key,b.residue_key))))
                if (bin_index is None or place==bin_index) and (wanted is None or any(label in labels for label in wanted)):
                    listed_count+=1
                    # Negative keys retain only the shortest top contacts, including the original atom-index tie order.
                    key=(-rounded,-j,-i)
                    if len(closest)<top or key>closest[0][:3]:
                        entry=(*key,{'atoms':[j,i],'distance_angstrom':rounded,'labels':labels,
                                     'hydrogen_angle_degrees':round(max(angles),6) if angles else None})
                        if len(closest)<top: heapq.heappush(closest,entry)
                        else: heapq.heapreplace(closest,entry)
        cells[(a.model,cx,cy,cz)].append(i)
    # Centroid/extent must not mix independent models.
    models={}
    for model in sorted({a.model for a in atoms}):
        selected=[a for a in atoms if a.model==model]
        points=[(a.x,a.y,a.z) for a in selected]
        centroid=point_centroid(points)
        models[model]={'atoms':len(points),'centroid':centroid,
                       'bounds':[[min(p[k] for p in points),max(p[k] for p in points)] for k in range(3)],
                       'extent':max(math.dist(p,centroid) for p in points)}
    selected=[entry[3] for entry in sorted(closest,reverse=True)]
    referenced=sorted({i for contact in selected for i in contact['atoms']})
    report={'schema':'structure-geometry/1','source_sha256':structure['source_sha256'],
            'atom_count':len(atoms),'residue_count':len({a.residue_key for a in atoms}),
            'chain_count':len({(a.model,a.chain) for a in atoms}),'models':models,
            'cutoff_angstrom':cutoff,'contact_count':contact_count,'contacts':selected,
            'atom_references':{str(i):asdict(atoms[i]) for i in referenced},
            'omitted_contacts':listed_count-len(selected),'contact_types':dict(types),
            'residue_contact_pairs':len(residue_pairs),
            'interfaces':[{'chains':list(pair),'contacts':count} for pair,count in sorted(interfaces.items())],
            'alternate_location_atoms':sum(bool(a.altloc) for a in atoms),
            'missing_coordinates':'not inferred from absent records',
            'interpretation':'geometry-based candidates only; hydrogen subset uses explicit H on N/O and oxygen acceptors; '
                             'ionic candidates use nominal CCD ions, standard residue and nucleotide phosphate charge-site proxies; '
                             'metal coordination uses N/O/S proximity; RNA edge labels use canonical heavy-atom pairs; '
                             'no proven bonds or assigned base-pair orientations'}
    if counts is not None:
        report['distance_histogram']={'bin_angstrom':distance_bin,'counts':counts,'scope':'every contact within cutoff, before top'}
    if wanted is not None or bin_index is not None:
        report['listed_contacts']=listed_count
    if wanted is not None:
        report['listed_labels']=list(wanted)
    if bin_index is not None:
        report['listed_bin']=[round(bin_index*distance_bin,9),round((bin_index+1)*distance_bin,9)]
    return report


def structure_analysis(structure, *, format=None, max_atoms=None, model=None, include_connections=False, **geometry_options):
    """Compute reports from one coordinate parse, returning only JSON-ready values.

    Opt-in deposited connections require original text: unlike geometry, the
    canonical annotations contain non-coordinate PDB/mmCIF records. They are
    untruncated and are not inferred bonds or geometry candidates. The
    combined text path shares one source traversal and SHA-256. Parsed
    coordinates and contact caches do not survive this call.
    """
    if type(include_connections) is not bool:
        raise ValueError('include_connections must be a boolean')
    if include_connections and not isinstance(structure, str):
        raise ValueError('deposited connections require original structure text')
    records = [] if include_connections else None
    parsed = _select_structure(structure, format=format, max_atoms=max_atoms, connections=records)
    report = {'composition': element_composition(parsed, model=model),
              'geometry': geometry(parsed, model=model, **geometry_options)}
    if records is not None:
        report['connections'] = _connection_report(records, format=parsed['format'],
                                                   source_sha256=parsed['source_sha256'],
                                                   atoms=_select_structure(parsed, model=model)['atoms'])
    return report


def structure_graph(structure, *, model=None, cutoff=4.0, top=100, distance_bin=None):
    """One model's atoms and contact edges; ``distance_bin`` carries geometry's distance_histogram (every contact)."""
    atoms = structure['atoms']
    models = sorted({atom.model for atom in atoms})
    if model is None and len(models) != 1:
        raise ValueError('select --model from: ' + ', '.join(models))
    model = models[0] if model is None else model
    selected = [atom for atom in atoms if atom.model == model]
    if not selected:
        raise ValueError('unknown coordinate model: ' + model)
    report = geometry({**structure, 'atoms': selected}, cutoff=cutoff, top=top, distance_bin=distance_bin)
    nodes = [{'id': 'm', 'type': 'Model', 'name': model}]
    edges = []
    residues = {}
    for i, atom in enumerate(selected):
        if atom.residue_key not in residues:
            residue_id = residues[atom.residue_key] = f'r{len(residues)}'
            label = f'{atom.chain or "_"}/{atom.residue}{atom.residue_id}'
            nodes.append({'id': residue_id, 'type': 'Residue', 'name': label, 'chain': atom.chain,
                          'residue': atom.residue, 'residue_id': atom.residue_id})
            edges.append({'source': 'm', 'relation': 'hasResidue', 'target': residue_id})
        atom_id = f'a{i}'
        nodes.append({**asdict(atom), 'source_atom_id': atom.id, 'id': atom_id, 'type': 'Atom'})
        edges.append({'source': residues[atom.residue_key], 'relation': 'hasAtom', 'target': atom_id})
    for contact in report['contacts']:
        a, b = contact['atoms']
        edges.append({'source': f'a{a}', 'relation': 'nearAtom', 'target': f'a{b}', 'symmetric': True,
                      'distance_angstrom': contact['distance_angstrom'], 'labels': contact['labels']})
    graph = {'schema': 'structure-graph/1', 'source_sha256': structure['source_sha256'], 'model': model,
             'unit': 'angstrom', 'cutoff_angstrom': cutoff, 'contact_count': report['contact_count'],
             'omitted_contacts': report['omitted_contacts'], 'nodes': nodes, 'edges': edges}
    if distance_bin is not None:
        graph['distance_histogram'] = report['distance_histogram']
    return graph


def structure_backbone_paths(graph):
    """Observed polymer guide paths using C-alpha or sugar C4' coordinates.

    These are display guides, not chemical bonds or secondary structure.
    Do not bridge missing/ambiguous representatives, insertion codes, gaps in
    deposited residue numbering, alternate conformations or large distances.
    Return original graph atom IDs; no new coordinates are generated.
    """
    if graph.get('schema') != 'structure-graph/1' or graph.get('unit') != 'angstrom':
        raise ValueError('expected structure-graph/1 in angstrom')
    amino = frozenset('ALA ARG ASN ASP CYS GLN GLU GLY HIS ILE LEU LYS MET PHE PRO SER THR TRP TYR VAL'.split())
    dna = frozenset(('DA', 'DC', 'DG', 'DT', 'DI', 'DU'))
    rna = frozenset(('A', 'C', 'G', 'U', 'I'))
    chains = defaultdict(dict)
    seen = set()
    for atom in graph['nodes']:
        if atom['type'] != 'Atom':
            continue
        if atom['id'] in seen:
            raise ValueError('duplicate atom ID')
        seen.add(atom['id'])
        if atom.get('hetero'):
            continue
        if atom['model'] != graph['model']:
            raise ValueError('mixed coordinate models')
        key = (atom['residue_id'], atom['residue'])
        chains[atom['chain']].setdefault(key, []).append(atom)

    paths = []
    for chain, residues in chains.items():
        run = []
        previous = None

        def flush():
            if run:
                paths.append({'chain': chain, 'kind': run[0][0],
                              'atom_ids': [item[2]['id'] for item in run]})
                run.clear()

        for (residue_id, residue), atoms in residues.items():
            kind = ('protein' if residue in amino else 'dna' if residue in dna
                    else 'rna' if residue in rna else None)
            marker = 'CA' if kind == 'protein' else "C4'"
            candidates = [a for a in atoms if a['name'] == marker
                          and a.get('observation_status') not in ('zero-occupancy', 'unknown-occupancy')]
            blank = [a for a in candidates if not a['altloc']]
            choices = blank if blank else candidates
            if (kind is None or not re.fullmatch(r'-?[0-9]+', residue_id)
                    or len(choices) != 1):
                flush()
                previous = None
                continue
            atom = choices[0]
            point = tuple(atom[k] for k in 'xyz')
            if not all(math.isfinite(v) for v in point):
                raise ValueError('nonfinite guide coordinate')
            number = int(residue_id)
            current = (kind, number, atom, point)
            if previous is not None:
                old_kind, old_number, old_atom, old_point = previous
                incompatible = (old_atom['altloc'] and atom['altloc']
                                and old_atom['altloc'] != atom['altloc'])
                limit = 5.0 if kind == 'protein' else 9.0
                if (old_kind != kind or number != old_number + 1 or incompatible
                        or not 0 < math.dist(old_point, point) <= limit):
                    flush()
            run.append(current)
            previous = current
        flush()
    return paths


def structure_observations(text, *, format='cif'):
    """Preserve deposited missingness evidence, never invent atom positions.

    mmCIF: retain the complete selected unobserved/zero-occupancy category
    rows. PDB: retain each applicable REMARK line verbatim (including model
    ranges and headers; no guess at ambiguous legacy record columns).
    Actual coordinate occupancies are checked independently. Absence of a
    declaration is not proof of a complete model; hydrogens, modified
    residues and biological assembly coverage are not inferred.
    """
    if format not in ('cif', 'pdb'):
        raise ValueError('format must be cif or pdb')
    declarations, zero, unknown, seqres = [], [], [], []
    counts = Counter()

    def occupancy(identity, raw):
        if raw in ('', '.', '?', None):
            unknown.append(identity)
            return
        value = float(raw)
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError('occupancy must be finite in [0,1]')
        if value == 0:
            zero.append(identity)

    if format == 'pdb':
        model = '1'
        for number, line in enumerate(text.splitlines(), 1):
            if line.startswith('MODEL '):
                model = line[10:14].strip()
            if line.startswith('SEQRES '):
                seqres.append(line)
            if line[:10] in ('REMARK 465', 'REMARK 470', 'REMARK 475', 'REMARK 480'):
                code = line[7:10]
                declarations.append({'record': 'REMARK ' + code, 'line': number, 'raw': line})
                counts[code] += 1
            if line[:6].strip() in ('ATOM', 'HETATM'):
                occupancy({'model': model, 'source_atom_id': line[6:11].strip(),
                           'chain': line[21:22].strip(), 'residue_id': line[22:27].strip(),
                           'name': line[12:16].strip(), 'altloc': line[16:17].strip()},
                          line[54:60].strip())
    else:
        prefixes = ('_atom_site.', '_pdbx_unobs_or_zero_occ_residues.',
                    '_pdbx_unobs_or_zero_occ_atoms.')
        for row in _cif_rows(text, prefixes):
            first = next(iter(row))
            if first.startswith('_atom_site.'):
                def get(*names, default=''):
                    return next((row['_atom_site.' + name] for name in names
                                 if row.get('_atom_site.' + name) not in (None, '.', '?')), default)
                occupancy({'model': get('pdbx_PDB_model_num', default='1'),
                           'source_atom_id': get('id'), 'chain': get('auth_asym_id', 'label_asym_id'),
                           'residue_id': get('auth_seq_id', 'label_seq_id') + get('pdbx_PDB_ins_code'),
                           'name': get('auth_atom_id', 'label_atom_id'), 'altloc': get('label_alt_id')},
                          get('occupancy'))
            else:
                prefix = first.split('.', 1)[0] + '.'
                flag = row.get(prefix + 'occupancy_flag')
                status = {'1': 'unobserved', '0': 'zero-occupancy'}.get(flag, 'unknown')
                declarations.append({'record': prefix[:-1], 'status': status, 'fields': row})
                counts[status] += 1
    return {'schema': 'structure-observations/1', 'format': format,
            'source_sha256': hashlib.sha256(text.encode()).hexdigest(),
            'declarations': declarations, 'declaration_counts': dict(counts),
            'zero_occupancy_atoms': zero, 'unknown_occupancy_atoms': unknown,
            'seqres_records': seqres,
            'scope': 'all deposited models; coordinate completeness not inferred'}


def structure_connections(text, *, format='cif'):
    """Expose deposited connection declarations separately from geometry candidates.

    mmCIF struct_conn and struct_conn_type loop rows retain all deposited
    fields and their order, without inferring missing links or bond
    identities. Each _struct_conn record also carries ``ends``: the two
    deposited atoms its partners resolve to (same shape as geometry's
    atom_references), or None per partner when absent or ambiguous, so a
    summary line can sit beside the full deposited fields. Legacy PDB
    SSBOND/LINK/CONECT records remain verbatim: CONECT does not by itself
    establish a chemical bond type. No top-N truncation. When coordinates
    cannot be parsed within the atom bound, the deposited records are still
    returned with unresolved ends.
    """
    if format not in ('cif', 'pdb'):
        raise ValueError('format must be cif or pdb')
    if not isinstance(text, str):
        raise TypeError('text must be a string')
    records = []
    try:
        parsed = _parse_structure(text, format=format, max_atoms=20000, connections=records)
    except ValueError:
        if format == 'pdb':
            records = [_pdb_connection(number, line, record)
                       for number, line in enumerate(text.splitlines(), 1)
                       if (record := line[:6].strip()) in _PDB_CONNECTIONS]
        else:
            records = [_cif_connection(row) for row in _cif_rows(text, _CIF_CONNECTIONS)]
        return _connection_report(records, format=format,
                                  source_sha256=hashlib.sha256(text.encode()).hexdigest())
    return _connection_report(records, format=format,
                              source_sha256=parsed['source_sha256'], atoms=parsed['atoms'])
