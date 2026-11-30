(() => {
  'use strict';
  const raw = 'https://raw.githubusercontent.com/mathorn1973/twist-j/';
  const repo = 'https://github.com/mathorn1973/twist-j';
  const byId = id => document.getElementById(id);
  const status = byId('lab-status'), results = byId('lab-results'), count = byId('lab-count');
  const search = byId('lab-search'), queue = byId('lab-queue'), kind = byId('lab-kind');
  const position = byId('lab-position'), researchClass = byId('lab-class');
  const collection = byId('lab-collection'), pages = byId('lab-pages');
  const statuses = ['T-LOCK', 'T', 'D', 'C', 'H', 'O', 'F'];
  const pageSize = 30;
  const queueTokens = row => row.queue.split(';').map(s=>s.trim().replace(/\.$/,''));
  const documents = {frontier:'FRONTIER.md', registry:'REGISTRY.tsv'};
  const records = {};
  let pin = '', registryHash = '', page = 0, selected = '';
  const registryById = new Map();
  const frontierById = new Map();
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
  function parseRegistry(text) {
    const lines = text.replace(/\r?\n$/, '').split(/\r?\n/);
    if (lines.shift() !== 'claim_id\tstatus\tscope\tcanon_section\tevidence\tfalsifier') throw new Error('Unexpected registry schema');
    const seen = new Set();
    if (!lines.length) throw new Error('Empty registry');
    return lines.map((line, index) => {
      const fields = line.split('\t');
      const [id, kind, scope, section, evidence, falsifier] = fields;
      if (fields.length !== 6 || !/^[A-Z0-9][A-Z0-9_.-]*$/.test(id) || seen.has(id) ||
          !statuses.includes(kind) || !scope || !section || !evidence) throw new Error('Invalid registry row');
      seen.add(id);
      return {id, kind, scope, section, evidence, falsifier, line:index+2};
    });
  }

  function registryUrl(row) {
    return repo + '/blob/' + pin + '/canon/REGISTRY.tsv?plain=1#L' + row.line;
  }
  function evidenceUrl(row) {
    if (row.evidence === 'inline') {
      const textFragment = encodeURIComponent(row.id).replace(/-/g, '%2D');
      return raw + pin + '/canon/CANON.md#:~:text=' + textFragment;
    }
    const parts = row.evidence.split('/');
    if (!['probes', 'reproduce'].includes(parts[0]) || !parts.every(p => /^[\w-][\w.-]*$/.test(p))) return registryUrl(row);
    const type = /\.\w+$/.test(parts[parts.length-1]) ? '/blob/' : '/tree/';
    return repo + type + pin + '/' + parts.map(encodeURIComponent).join('/');
  }
  function workUrl(id, pulls) {
    return repo + (pulls ? '/pulls' : '/issues') + '?q=' + encodeURIComponent((pulls ? 'is:pr "' : 'is:issue "') + id + '"');
  }
  function brief(row, frontier) {
    const data = {
      schema:'twistj-claim-brief/v1', content_commit:pin, registry_sha256:registryHash,
      claim_id:row.id, status:row.kind, scope:row.scope, canon_section:row.section,
      evidence:row.evidence, falsifier:row.falsifier,
      registry_url:registryUrl(row), evidence_url:evidenceUrl(row),
      lab_url:'https://twistj.com/lab/?claim=' + encodeURIComponent(row.id),
      issues_url:workUrl(row.id, false), pulls_url:workUrl(row.id, true),
      agent_guide_url:'https://twistj.com/lab/agent.md'
    };
    if (frontier) data.frontier = {program:frontier.group, queue:frontier.queue, decision:frontier.decision};
    return JSON.stringify(data, null, 2);
  }
  function addActions(detail, row, frontier) {
    const actions = node('div', undefined, 'lab-actions');
    const feedback = node('span');
    feedback.setAttribute('role', 'status');
    const copy = node('button', 'Copy agent brief');
    copy.type = 'button';
    let fallback;
    copy.addEventListener('click', async () => {
      const text = brief(row, frontier);
      try {
        await navigator.clipboard.writeText(text);
        feedback.textContent = 'Agent brief copied.';
        if (fallback) fallback.hidden = true;
      } catch {
        if (!fallback) {
          fallback = node('textarea');
          fallback.readOnly = true;
          fallback.setAttribute('aria-label', 'Agent brief for ' + row.id);
          detail.append(fallback);
        }
        fallback.value = text;
        fallback.hidden = false;
        feedback.textContent = 'Select and copy the brief below.';
        fallback.focus();
        fallback.select();
      }
    });
    actions.append(copy, link('Link to claim', '?claim=' + encodeURIComponent(row.id)),
      link('Open in installed lab', 'twistj-lab://open/' + pin + '/' + encodeURIComponent(row.id)), feedback);
    detail.append(actions);
  }
  function field(list, label, value) {
    const definition = node('dd');
    definition.append(value);
    list.append(node('dt', label), definition);
  }
  function detailFor(item, isFrontier) {
    const detail = node('details', undefined, 'lab-item');
    detail.id = item.id;
    const summary = node('summary', item.id + ' [' + item.kind + ']');
    detail.append(summary);
    const row = isFrontier ? registryById.get(item.id) : item;
    const frontier = isFrontier ? item : frontierById.get(item.id);
    if (frontier) detail.append(node('p', frontier.queue, 'lab-meta'));
    const list = node('dl');
    field(list, 'Scope', item.scope);
    if (frontier) field(list, 'Decision', frontier.decision);
    if (row) {
      field(list, 'Canon section', row.section);
      field(list, 'Evidence', link(row.evidence, evidenceUrl(row)));
      if (!frontier || row.falsifier !== frontier.decision) {
        field(list, 'Falsifier', row.falsifier || 'No falsifier recorded in this row.');
      }
    }
    detail.append(list);
    const links = node('p', undefined, 'lab-meta');
    if (frontier) links.append(link('Pinned frontier', repo + '/blob/' + pin + '/canon/FRONTIER.md'), ' · ');
    if (row) links.append(link('Registry row', registryUrl(row)), ' · ');
    links.append(link('Search issues', workUrl(item.id, false)), ' · ', link('Search pull requests', workUrl(item.id, true)));
    detail.append(links);
    if (row) addActions(detail, row, frontier);
    return detail;
  }

  function render() {
    const term = search.value.toLowerCase().trim();
    const isFrontier = collection.value === 'frontier';
    const rows = records[collection.value];
    const filtered = rows.filter(row => {
      if (kind.value && row.kind !== kind.value) return false;
      if (isFrontier && [position, queue, researchClass].some(el => el.value && !queueTokens(row).includes(el.value))) return false;
      if (selected) return row.id === selected;
      const fields = isFrontier ? [row.id, row.group, row.scope, row.queue, row.decision] :
        [row.id, row.section, row.scope, row.evidence, row.falsifier];
      return !term || fields.join(' ').toLowerCase().includes(term);
    });
    const start = page * pageSize;
    const visible = filtered.slice(start, start + pageSize);
    pages.hidden = filtered.length <= pageSize;
    byId('lab-prev').disabled = page === 0;
    byId('lab-next').disabled = start + pageSize >= filtered.length;
    count.textContent = filtered.length + ' of ' + rows.length + (isFrontier ? ' open entries' : ' registry entries') +
      (pages.hidden ? '' : ' · Showing ' + (start+1) + ' to ' + (start+visible.length));
    results.replaceChildren();
    if (!visible.length) {
      results.append(node('p', selected ? 'This claim ID is absent from the verified collection. Clear the search to browse.' :
        'No entries match these filters.'));
    }
    let group = '', section = results;
    for (const row of visible) {
      if (isFrontier && group !== row.group) {
        group = row.group; section = node('section', undefined, 'lab-group');
        section.append(node('h3', group)); results.append(section);
      }
      const detail = detailFor(row, isFrontier);
      if (selected === row.id) detail.open = true;
      section.append(detail);
    }
  }
  function configure() {
    const isFrontier = collection.value === 'frontier';
    const rows = records[collection.value];
    const choices = isFrontier ? ['O','H'] : statuses;
    kind.replaceChildren(new Option('All (' + rows.length + ')', ''));
    for (const code of choices) {
      const n = rows.filter(r => r.kind === code).length;
      kind.add(new Option(code + ' (' + n + ')', code));
    }
    for (const filter of [position, queue, researchClass]) {
      filter.parentElement.hidden = !isFrontier;
      filter.value = '';
      if (isFrontier) for (const opt of filter.options) {
        const n = opt.value ? rows.filter(r => queueTokens(r).includes(opt.value)).length : rows.length;
        opt.textContent = (opt.value || 'All') + ' (' + n + ')';
      }
    }
  }
  function applyFilter(event) {
    const address = new URL(location.href);
    if (selected) {
      if (event.target !== search) search.value = '';
      selected = '';
      address.searchParams.delete('claim');
    }
    if (event.target === collection) {
      configure();
      if (collection.value === 'registry') address.searchParams.set('view', 'registry');
      else address.searchParams.delete('view');
    }
    history.replaceState(null, '', address);
    page = 0;
    render();
  }
  async function load() {
    const activation = decode(await bytes(raw + 'main/STATUS.md'));
    function activationField(name, pattern) {
      const match = new RegExp('^' + name + ':[ \\t]*(' + pattern + ')[ \\t]*\\r?$','m').exec(activation);
      if (!match) throw new Error('Invalid activation field');
      return match[1];
    }
    activationField('STATE','ACTIVE');
    activationField('AUTHORITY','mathorn1973/twist-j main');
    const version = activationField('CANON','Public Canon v[1-9][0-9]*');
    const tag = activationField('TAG','canon-v[1-9][0-9]*');
    pin = activationField('CONTENT_COMMIT','[0-9a-f]{40}');
    const canonHash = activationField('CANON_SHA256','[0-9a-f]{64}');
    if (tag !== 'canon-'+version.split(' ').pop()) throw new Error('Version mismatch');
    const manifest = decode(await bytes(raw+pin+'/canon/SHA256SUMS'));
    function hashFor(path) {
      const rows = manifest.split(/\r?\n/).map(s=>s.trim().split(/\s+/)).filter(r=>r[1]===path);
      if (rows.length!==1 || !/^[0-9a-f]{64}$/.test(rows[0][0])) throw new Error('Missing digest');
      return rows[0][0];
    }
    if (hashFor('canon/CANON.md') !== canonHash) throw new Error('Manifest mismatch');
    const names = Object.keys(documents);
    const loads = await Promise.allSettled(names.map(async name => {
      const path = 'canon/' + documents[name];
      const sha = hashFor(path);
      const contents = await bytes(raw + pin + '/' + path);
      if (await digest(contents) !== sha) throw new Error('Checksum mismatch');
      if (name === 'registry') {
        registryHash = sha;
        return parseRegistry(decode(contents));
      }
      return parseFrontier(decode(contents));
    }));
    for (const [i, name] of names.entries()) {
      if (loads[i].status === 'fulfilled') {
        records[name] = loads[i].value;
        const lookup = name === 'frontier' ? frontierById : registryById;
        for (const row of records[name]) lookup.set(row.id, row);
      }
    }
    let frontierConflict = false;
    if (records.frontier && records.registry) {
      const open = records.registry.filter(r => r.kind === 'O' || r.kind === 'H');
      frontierConflict = open.length !== frontierById.size || open.some(row => {
        const entry = frontierById.get(row.id);
        return !entry || entry.kind !== row.kind || entry.scope !== row.scope || entry.decision !== row.falsifier;
      });
      if (frontierConflict) {
        delete records.frontier;
        frontierById.clear();
      }
    }
    status.replaceChildren(version + ' · ', link('Declared content commit', repo + '/commit/' + pin), ' · ',
      link('Activation record', repo + '/blob/main/STATUS.md'));
    for (const name of names) {
      const label = name === 'frontier' ? 'Frontier' : 'Registry';
      if (records[name]) {
        status.append(' · ' + label + ' SHA-256 verified');
      } else {
        collection.querySelector('option[value="' + name + '"]').disabled = true;
        const reason = name === 'frontier' && frontierConflict ? ' disagrees with the verified registry. ' : ' unavailable or failed verification. ';
        status.append(' · ' + label + reason,
          link('Read ' + label + ' source', repo + '/blob/' + pin + '/canon/' + documents[name]));
      }
    }
    if (!Object.keys(records).length) return;
    const params = new URLSearchParams(location.search);
    selected = params.get('claim') || '';
    const preferRegistry = selected !== '' || params.get('view') === 'registry';
    const preferred = preferRegistry ? 'registry' : 'frontier';
    collection.value = records[preferred] ? preferred : Object.keys(records)[0];
    configure();
    search.value = selected;
    byId('lab-controls').hidden = false;
    for (const el of [collection, search, position, queue, researchClass, kind]) {
      el.addEventListener(el === search ? 'input' : 'change', applyFilter);
    }
    for (const [id, delta] of [['lab-prev', -1], ['lab-next', 1]]) {
      byId(id).addEventListener('click', () => {
        page += delta;
        render();
        results.querySelector('summary')?.focus();
      });
    }
    render();
    if (selected) results.scrollIntoView();
  }
  load().catch(() => {
    results.replaceChildren();
    count.textContent = '';
    pages.hidden = true;
    byId('lab-controls').hidden = true;
    status.replaceChildren('The active snapshot could not be loaded or checked. Read the ',
      link('Frontier', repo+'/blob/main/canon/FRONTIER.md'), ' or the ',
      link('Registry', repo+'/blob/main/canon/REGISTRY.tsv'), ' on GitHub.');
  });
})();
