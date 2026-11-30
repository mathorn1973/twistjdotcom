(() => {
  'use strict';
  const raw = 'https://raw.githubusercontent.com/mathorn1973/twist-j/';
  const repo = 'https://github.com/mathorn1973/twist-j';
  const byId = id => document.getElementById(id);
  const status = byId('lab-status'), results = byId('lab-results'), count = byId('lab-count');
  const search = byId('lab-search'), queue = byId('lab-queue'), kind = byId('lab-kind');
  const position = byId('lab-position'), researchClass = byId('lab-class');
  const queueTokens = row => row.queue.split(';').map(s=>s.trim().replace(/\.$/,''));
  let entries = [], pin = '';
  function node(tag, text, cls) {
    const el = document.createElement(tag);
    if (text !== undefined) el.textContent = text;
    if (cls) el.className = cls;
    return el;
  }
  function link(label, url) {
    const a = node('a', label); a.href = url; return a;
  }
  async function bytes(url) {
    const response = await fetch(url, {cache:'no-store', credentials:'omit', signal: AbortSignal.timeout(20000)});
    if (!response.ok) throw new Error('Source unavailable');
    return await response.arrayBuffer();
  }
  const decode = b => new TextDecoder('utf-8', {fatal:true}).decode(b);
  async function digest(b) {
    return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', b)), x => x.toString(16).padStart(2,'0')).join('');
  }
  function parseFrontier(text) {
    let group = '', current = null, field = 'scope';
    const rows = [];
    let total = null;
    for (const line of text.split(/\r?\n/)) {
      const footer = /^Live total: (\d+)\.$/.exec(line);
      if (footer) { if (total !== null) throw new Error('Duplicate total'); total = Number(footer[1]); current = null; continue; }
      if (total !== null && line.trim()) throw new Error('Unexpected text after total');
      if (line.startsWith('## ')) { group = line.slice(3).replace(/\s*\(`[^\x60]+`\)$/, ''); current = null; continue; }
      const claim = /^- ([A-Z0-9][A-Z0-9_.-]*) \[([OH])\]:\s*(.*)$/.exec(line);
      if (claim) {
        if (!group || rows.some(r => r.id === claim[1])) throw new Error('Unexpected frontier structure');
        current = {group, id:claim[1], kind:claim[2], scope:claim[3], queue:'', decision:''};
        rows.push(current); field = 'scope'; continue;
      }
      if (/^- /.test(line) && group) throw new Error('Unexpected claim format');
      if (!current || !line.trim()) continue;
      if (line.startsWith('  Queue: ')) { current.queue = line.slice(9); field = 'queue'; }
      else if (line.startsWith('  Decision: ')) { current.decision = line.slice(12); field = 'decision'; }
      else if (/^\s+/.test(line)) current[field] += ' ' + line.trim();
      else throw new Error('Unexpected frontier line');
    }
    if (total !== rows.length || rows.some(r => !r.queue || !r.decision)) throw new Error('Incomplete frontier');
    return rows;
  }
  function render() {
    const term = search.value.toLowerCase().trim();
    const filtered = entries.filter(r => (!kind.value || r.kind === kind.value) &&
      [position, queue, researchClass].every(el => !el.value || queueTokens(r).includes(el.value)) &&
      (!term || [r.id,r.group,r.scope,r.queue,r.decision].join(' ').toLowerCase().includes(term)));
    count.textContent = filtered.length + ' of ' + entries.length + ' open entries';
    results.replaceChildren();
    let group = '', section;
    for (const row of filtered) {
      if (group !== row.group) {
        group = row.group; section = node('section',undefined,'lab-group');
        section.append(node('h3',group)); results.append(section);
      }
      const detail = node('details',undefined,'lab-item');
      detail.id = row.id;
      detail.append(node('summary',row.id + ' [' + row.kind + ']'));
      detail.append(node('p',row.queue,'lab-meta'),node('p',row.scope),node('p','Decision: '+row.decision));
      const links = node('p',undefined,'lab-meta');
      links.append(link('Pinned frontier',repo+'/blob/'+pin+'/canon/FRONTIER.md'),document.createTextNode(' · '),
        link('Registry',repo+'/blob/'+pin+'/canon/REGISTRY.tsv'),document.createTextNode(' · '),
        link('Search issues',repo+'/issues?q='+encodeURIComponent('is:issue "'+row.id+'"')),document.createTextNode(' · '),
        link('Search pull requests',repo+'/pulls?q='+encodeURIComponent('is:pr "'+row.id+'"')));
      detail.append(links); section.append(detail);
    }
  }
  async function load() {
    const text = decode(await bytes(raw+'main/STATUS.md'));
    function field(name,re) {
      const match = new RegExp('^'+name+':\\s*('+re+')\\s*$','m').exec(text);
      if (!match) throw new Error('Invalid activation field');
      return match[1];
    }
    field('STATE','ACTIVE');
    field('AUTHORITY','mathorn1973/twist-j main');
    const version = field('CANON','Public Canon v[1-9][0-9]*');
    const tag = field('TAG','canon-v[1-9][0-9]*');
    pin = field('CONTENT_COMMIT','[0-9a-f]{40}');
    const canonHash = field('CANON_SHA256','[0-9a-f]{64}');
    if (tag !== 'canon-'+version.split(' ').pop()) throw new Error('Version mismatch');
    const manifest = decode(await bytes(raw+pin+'/canon/SHA256SUMS'));
    function hashFor(path) {
      const rows = manifest.split(/\r?\n/).map(s=>s.trim().split(/\s+/)).filter(r=>r[1]===path);
      if (rows.length!==1 || !/^[0-9a-f]{64}$/.test(rows[0][0])) throw new Error('Missing digest');
      return rows[0][0];
    }
    if (hashFor('canon/CANON.md') !== canonHash) throw new Error('Manifest mismatch');
    const frontier = await bytes(raw+pin+'/canon/FRONTIER.md');
    if (await digest(frontier)!==hashFor('canon/FRONTIER.md')) throw new Error('Frontier checksum mismatch');
    entries = parseFrontier(decode(frontier));
    status.replaceChildren(document.createTextNode(version+' · Frontier SHA-256 verified against its pinned manifest. '),
      link('Declared content commit',repo+'/commit/'+pin),document.createTextNode(' · '),link('Activation record',repo+'/blob/main/STATUS.md'));
    status.append(node('span',' This is a byte-integrity check, not a release or scientific verification.','lab-meta'));
    for (const el of [position,queue,researchClass,kind]) {
      for (const opt of el.options) {
        const n = opt.value ? entries.filter(r => el === kind ? r.kind === opt.value : queueTokens(r).includes(opt.value)).length : entries.length;
        opt.textContent = (opt.value || 'All') + ' (' + n + ')';
      }
    }
    byId('lab-controls').hidden = false;
    for (const el of [search,position,queue,researchClass,kind]) el.addEventListener(el===search?'input':'change',render);
    render();
  }
  load().catch(() => {
    entries=[]; results.replaceChildren(); count.textContent='';
    byId('lab-controls').hidden=true;
    status.replaceChildren(document.createTextNode('The live snapshot could not be loaded or checked. No cached scientific status is shown. '),link('Read the source on GitHub',repo+'/blob/main/canon/FRONTIER.md'));
  });
})();
