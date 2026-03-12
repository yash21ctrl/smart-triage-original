import csv, json, os, sys, random, math, itertools, time
from copy import deepcopy

def solve(input_csv='patients.csv', output_json='submission.json'):
    if not os.path.exists(input_csv):
        print(f"Error: {input_csv} not found."); return

    START_TIME = time.time()
    
    patients = []
    with open(input_csv, 'r', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            patients.append({
                'id':       row['patient_id'].strip(),
                'severity': int(row['severity']),
                'arrival':  int(row['arrival_time']),
                'duration': int(row['treatment_time']),
                'spec':     row['required_specialization'].strip().upper()
            })
    patients.sort(key=lambda x: x['arrival'])
    pm = {p['id']: p for p in patients}
    n = len(patients)

    DOCTORS = [
        {'id': 'Doctor_T', 'role': 'TRAUMA'},
        {'id': 'Doctor_C', 'role': 'CARDIO'},
        {'id': 'Doctor_G', 'role': 'GENERAL'},
    ]
    doc_role = {d['id']: d['role'] for d in DOCTORS}
    doc_ids = [d['id'] for d in DOCTORS]
    
    def can_treat(role, spec):
        return role == 'GENERAL' or role == spec

    def total_risk(asgn):
        risk = 0
        for did in doc_ids:
            t = 0
            for pid in asgn[did]:
                p = pm[pid]
                start = max(t, p['arrival'])
                risk += p['severity'] * (start - p['arrival'])
                t = start + p['duration']
        return risk

    def build_treatments(asgn):
        treatments = []
        for doc in DOCTORS:
            t = 0
            for pid in asgn[doc['id']]:
                p = pm[pid]
                start = max(t, p['arrival'])
                end = start + p['duration']
                treatments.append({"patient_id": pid, "doctor_id": doc['id'],
                                    "start_time": start, "end_time": end})
                t = end
        return sorted(treatments, key=lambda x: x['start_time'])

    # ══════════════════════════════════════════════════════════════
    # GREEDY STRATEGIES
    # ══════════════════════════════════════════════════════════════
    
    def greedy(formula, dynamic_g=True):
        docs = [{'id': d['id'], 'role': d['role'], 'free_at': 0} for d in DOCTORS]
        asgn = {d['id']: [] for d in DOCTORS}
        done, pool, p_idx, t = set(), [], 0, 0

        while len(done) < n:
            while p_idx < n and patients[p_idx]['arrival'] <= t:
                pool.append(patients[p_idx]); p_idx += 1

            if dynamic_g and pool:
                trauma_r = sum(p['severity']*(t-p['arrival']+1) for p in pool if p['spec']=='TRAUMA')
                cardio_r = sum(p['severity']*(t-p['arrival']+1) for p in pool if p['spec']=='CARDIO')
                general_r = sum(p['severity']*(t-p['arrival']+1) for p in pool if p['spec']=='GENERAL')
                max_r = max(trauma_r, cardio_r, general_r)
                if trauma_r == max_r:
                    g_pref = 'TRAUMA'
                elif cardio_r == max_r:
                    g_pref = 'CARDIO'
                else:
                    g_pref = 'GENERAL'
            else:
                g_pref = None

            docs.sort(key=lambda d: (d['free_at'], 0 if d['role'] != 'GENERAL' else 1))
            
            made = False
            for doc in docs:
                if doc['free_at'] > t: continue
                
                if doc['role'] == 'GENERAL' and g_pref:
                    compat = [p for p in pool if p['spec'] in (g_pref, 'GENERAL') and p['id'] not in done]
                    if not compat:
                        compat = [p for p in pool if p['id'] not in done]
                else:
                    compat = [p for p in pool if can_treat(doc['role'], p['spec']) and p['id'] not in done]
                
                if not compat: continue
                
                best = max(compat, key=lambda p: formula(p, t))
                asgn[doc['id']].append(best['id'])
                doc['free_at'] = max(t, best['arrival']) + best['duration']
                pool.remove(best); done.add(best['id']); made = True
                
            if not made:
                ev = ([patients[p_idx]['arrival']] if p_idx < n else []) + \
                     [d['free_at'] for d in docs if d['free_at'] > t]
                if ev: t = min(ev)
                else: break
        return asgn

    # ══════════════════════════════════════════════════════════════
    # WSPT-BASED ASSIGNMENTS
    # ══════════════════════════════════════════════════════════════
    
    def wspt_assignment(variant=0):
        asgn = {d['id']: [] for d in DOCTORS}
        doc_end = {d['id']: 0 for d in DOCTORS}
        
        by_spec = {'TRAUMA': [], 'CARDIO': [], 'GENERAL': []}
        for p in patients:
            by_spec[p['spec']].append(p)
        
        if variant == 0:
            for spec in by_spec:
                by_spec[spec].sort(key=lambda p: (-p['severity']/p['duration'], p['arrival']))
        elif variant == 1:
            for spec in by_spec:
                by_spec[spec].sort(key=lambda p: (-p['severity']**2/p['duration'], p['arrival']))
        elif variant == 2:
            for spec in by_spec:
                by_spec[spec].sort(key=lambda p: (-p['severity'], p['duration']))
        else:
            for spec in by_spec:
                by_spec[spec].sort(key=lambda p: (-p['severity'], p['arrival']))
        
        for p in by_spec['TRAUMA']:
            best_doc = min(['Doctor_T', 'Doctor_G'], key=lambda d: max(doc_end[d], p['arrival']))
            asgn[best_doc].append(p['id'])
            doc_end[best_doc] = max(doc_end[best_doc], p['arrival']) + p['duration']
        
        for p in by_spec['CARDIO']:
            best_doc = min(['Doctor_C', 'Doctor_G'], key=lambda d: max(doc_end[d], p['arrival']))
            asgn[best_doc].append(p['id'])
            doc_end[best_doc] = max(doc_end[best_doc], p['arrival']) + p['duration']
        
        for p in by_spec['GENERAL']:
            best_doc = min(doc_ids, key=lambda d: max(doc_end[d], p['arrival']))
            asgn[best_doc].append(p['id'])
            doc_end[best_doc] = max(doc_end[best_doc], p['arrival']) + p['duration']
        
        return asgn

    # ══════════════════════════════════════════════════════════════
    # INSERTION HEURISTIC
    # ══════════════════════════════════════════════════════════════
    
    def insertion_heuristic(sort_key):
        asgn = {d['id']: [] for d in DOCTORS}
        sorted_p = sorted(patients, key=sort_key)
        
        for p in sorted_p:
            best_risk = float('inf')
            best_doc = None
            best_pos = 0
            
            for doc in DOCTORS:
                if not can_treat(doc['role'], p['spec']):
                    continue
                
                seq = asgn[doc['id']]
                positions = range(len(seq) + 1) if len(seq) <= 15 else [0, len(seq)] + random.sample(range(1, max(1,len(seq))), min(8, len(seq)-1)) if len(seq) > 1 else [0, len(seq)]
                
                for pos in positions:
                    seq.insert(pos, p['id'])
                    r = total_risk(asgn)
                    if r < best_risk:
                        best_risk = r
                        best_doc = doc['id']
                        best_pos = pos
                    seq.pop(pos)
            
            if best_doc:
                asgn[best_doc].insert(best_pos, p['id'])
        
        return asgn

    # ══════════════════════════════════════════════════════════════
    # LOCAL SEARCH - FIXED VERSION
    # ══════════════════════════════════════════════════════════════
    
    def local_search_full(asgn, time_limit=30):
        start_t = time.time()
        asgn = {d: list(asgn[d]) for d in doc_ids}  # Make a copy
        cur = total_risk(asgn)
        
        while time.time() - start_t < time_limit:
            improved = False
            
            # ─── NEIGHBORHOOD 1: Adjacent Swaps ───
            for did in doc_ids:
                seq = asgn[did]
                for i in range(len(seq) - 1):
                    seq[i], seq[i+1] = seq[i+1], seq[i]
                    nr = total_risk(asgn)
                    if nr < cur:
                        cur = nr; improved = True
                    else:
                        seq[i], seq[i+1] = seq[i+1], seq[i]
            
            # ─── NEIGHBORHOOD 2: Random Swaps Within Doctor ───
            for did in doc_ids:
                seq = asgn[did]
                ln = len(seq)
                if ln < 2: continue
                
                if ln <= 25:
                    pairs = [(i,j) for i in range(ln) for j in range(i+2, ln)]
                else:
                    pairs = set()
                    for _ in range(80):
                        i, j = random.sample(range(ln), 2)
                        if i > j: i, j = j, i
                        if j > i + 1: pairs.add((i, j))
                    pairs = list(pairs)
                
                for i, j in pairs:
                    if time.time() - start_t > time_limit: break
                    seq[i], seq[j] = seq[j], seq[i]
                    nr = total_risk(asgn)
                    if nr < cur:
                        cur = nr; improved = True
                    else:
                        seq[i], seq[j] = seq[j], seq[i]
            
            # ─── NEIGHBORHOOD 3: Relocate Within Doctor ───
            for did in doc_ids:
                seq = asgn[did]
                if len(seq) < 2: continue
                
                indices = list(range(len(seq)))
                if len(indices) > 20:
                    indices = random.sample(indices, 20)
                
                for i in indices:
                    if time.time() - start_t > time_limit: break
                    if i >= len(seq): continue  # Safety check
                    
                    pid = seq[i]
                    seq.pop(i)
                    
                    best_j, best_r = i, cur
                    for j in range(len(seq) + 1):
                        seq.insert(j, pid)
                        nr = total_risk(asgn)
                        if nr < best_r:
                            best_r = nr
                            best_j = j
                        seq.pop(j)
                    
                    seq.insert(best_j, pid)
                    if best_r < cur:
                        cur = best_r
                        improved = True
            
            # ─── NEIGHBORHOOD 4: Cross-Doctor Insert ───
            for fd in doc_ids:
                if time.time() - start_t > time_limit: break
                if not asgn[fd]: continue
                
                indices = list(range(len(asgn[fd])))
                if len(indices) > 15:
                    indices = random.sample(indices, 15)
                
                for i in indices:
                    if time.time() - start_t > time_limit: break
                    if i >= len(asgn[fd]): continue
                    
                    pid = asgn[fd][i]
                    for td in doc_ids:
                        if td == fd: continue
                        if not can_treat(doc_role[td], pm[pid]['spec']): continue
                        
                        insert_positions = [0, len(asgn[td])]
                        if len(asgn[td]) > 2:
                            insert_positions += random.sample(range(1, len(asgn[td])), min(3, len(asgn[td])-1))
                        
                        for ins in insert_positions:
                            na = {d: list(asgn[d]) for d in doc_ids}
                            na[fd].pop(i)
                            na[td].insert(ins, pid)
                            nr = total_risk(na)
                            if nr < cur:
                                asgn = na
                                cur = nr
                                improved = True
                                break
                        if improved: break
                    if improved: break
                if improved: break
            
            # ─── NEIGHBORHOOD 5: Cross-Doctor Swap ───
            if not improved:
                for d1 in doc_ids:
                    if time.time() - start_t > time_limit: break
                    if not asgn[d1]: continue
                    
                    for d2 in doc_ids:
                        if d1 >= d2: continue
                        if not asgn[d2]: continue
                        if time.time() - start_t > time_limit: break
                        
                        max_tries = min(len(asgn[d1]) * len(asgn[d2]), 100)
                        tries = 0
                        
                        indices1 = list(range(len(asgn[d1])))
                        indices2 = list(range(len(asgn[d2])))
                        random.shuffle(indices1)
                        random.shuffle(indices2)
                        
                        for i in indices1[:15]:
                            if tries >= max_tries or improved: break
                            for j in indices2[:15]:
                                if tries >= max_tries: break
                                tries += 1
                                
                                p1, p2 = asgn[d1][i], asgn[d2][j]
                                if not can_treat(doc_role[d1], pm[p2]['spec']): continue
                                if not can_treat(doc_role[d2], pm[p1]['spec']): continue
                                
                                asgn[d1][i], asgn[d2][j] = p2, p1
                                nr = total_risk(asgn)
                                if nr < cur:
                                    cur = nr
                                    improved = True
                                    break
                                else:
                                    asgn[d1][i], asgn[d2][j] = p1, p2
                            if improved: break
                        if improved: break
                    if improved: break
            
            # ─── NEIGHBORHOOD 6: 2-opt (Segment Reversal) ───
            if not improved:
                for did in doc_ids:
                    seq = asgn[did]
                    if len(seq) < 4: continue
                    
                    for i in range(min(len(seq)-2, 15)):
                        if time.time() - start_t > time_limit: break
                        for j in range(i+2, min(i+12, len(seq))):
                            seq[i:j+1] = reversed(seq[i:j+1])
                            nr = total_risk(asgn)
                            if nr < cur:
                                cur = nr
                                improved = True
                            else:
                                seq[i:j+1] = reversed(seq[i:j+1])
                            if improved: break
                        if improved: break
                    if improved: break
            
            if not improved:
                break
                
        return asgn

    # ══════════════════════════════════════════════════════════════
    # FAST LOCAL SEARCH
    # ══════════════════════════════════════════════════════════════
    
    def local_search_fast(asgn, max_iters=5):
        asgn = {d: list(asgn[d]) for d in doc_ids}
        cur = total_risk(asgn)
        
        for _ in range(max_iters):
            improved = False
            
            # Adjacent swaps
            for did in doc_ids:
                seq = asgn[did]
                for i in range(len(seq) - 1):
                    seq[i], seq[i+1] = seq[i+1], seq[i]
                    nr = total_risk(asgn)
                    if nr < cur:
                        cur = nr; improved = True
                    else:
                        seq[i], seq[i+1] = seq[i+1], seq[i]
            
            # Cross-doctor moves (limited)
            for fd in doc_ids:
                if not asgn[fd]: continue
                for i in range(min(len(asgn[fd]), 10)):
                    pid = asgn[fd][i]
                    for td in doc_ids:
                        if td == fd: continue
                        if not can_treat(doc_role[td], pm[pid]['spec']): continue
                        
                        for ins in [0, len(asgn[td])]:
                            na = {d: list(asgn[d]) for d in doc_ids}
                            na[fd].pop(i)
                            na[td].insert(ins, pid)
                            nr = total_risk(na)
                            if nr < cur:
                                asgn = na
                                cur = nr
                                improved = True
                                break
                        if improved: break
                    if improved: break
                if improved: break
            
            if not improved:
                break
                
        return asgn

    # ══════════════════════════════════════════════════════════════
    # SIMULATED ANNEALING WITH REHEATING
    # ══════════════════════════════════════════════════════════════
    
    def simulated_annealing(asgn, iterations, temp):
        current = {d: list(asgn[d]) for d in doc_ids}
        cur_risk = total_risk(current)
        best = {d: list(current[d]) for d in doc_ids}
        best_risk = cur_risk
        
        no_improve = 0
        reheat_threshold = iterations // 4
        
        for step in range(iterations):
            t = temp * (0.9995 ** step)
            if t < 0.01: t = 0.01
            
            # Reheat if stuck
            if no_improve > reheat_threshold:
                t = temp * 0.3
                no_improve = 0
            
            move = random.choices([1, 2, 3, 4, 5], weights=[5, 3, 3, 2, 2])[0]
            old_state = {d: list(current[d]) for d in doc_ids}
            valid_move = True
            
            if move == 1:  # Adjacent swap
                did = random.choice(doc_ids)
                seq = current[did]
                if len(seq) >= 2:
                    i = random.randint(0, len(seq)-2)
                    seq[i], seq[i+1] = seq[i+1], seq[i]
                else:
                    valid_move = False
                    
            elif move == 2:  # Random swap
                did = random.choice(doc_ids)
                seq = current[did]
                if len(seq) >= 2:
                    i, j = random.sample(range(len(seq)), 2)
                    seq[i], seq[j] = seq[j], seq[i]
                else:
                    valid_move = False
                    
            elif move == 3:  # Cross-doctor move
                fd = random.choice(doc_ids)
                if not current[fd]:
                    valid_move = False
                else:
                    i = random.randint(0, len(current[fd])-1)
                    pid = current[fd][i]
                    compat = [d for d in doc_ids if d != fd and can_treat(doc_role[d], pm[pid]['spec'])]
                    if not compat:
                        valid_move = False
                    else:
                        td = random.choice(compat)
                        ins = random.randint(0, len(current[td]))
                        current[fd].pop(i)
                        current[td].insert(ins, pid)
                
            elif move == 4:  # Cross-doctor swap
                d1, d2 = random.sample(doc_ids, 2)
                if not current[d1] or not current[d2]:
                    valid_move = False
                else:
                    i = random.randint(0, len(current[d1])-1)
                    j = random.randint(0, len(current[d2])-1)
                    p1, p2 = current[d1][i], current[d2][j]
                    if not can_treat(doc_role[d1], pm[p2]['spec']) or not can_treat(doc_role[d2], pm[p1]['spec']):
                        valid_move = False
                    else:
                        current[d1][i], current[d2][j] = p2, p1
                
            elif move == 5:  # Relocate within doctor
                did = random.choice(doc_ids)
                seq = current[did]
                if len(seq) >= 2:
                    i = random.randint(0, len(seq)-1)
                    j = random.randint(0, len(seq)-1)
                    if i != j:
                        pid = seq.pop(i)
                        seq.insert(j, pid)
                    else:
                        valid_move = False
                else:
                    valid_move = False
            
            if not valid_move:
                continue
            
            new_risk = total_risk(current)
            delta = new_risk - cur_risk
            
            if delta < 0 or random.random() < math.exp(-delta / max(t, 0.01)):
                cur_risk = new_risk
                no_improve = 0
                if cur_risk < best_risk:
                    best = {d: list(current[d]) for d in doc_ids}
                    best_risk = cur_risk
            else:
                current = old_state
                no_improve += 1
                    
        return best

    # ══════════════════════════════════════════════════════════════
    # ITERATED LOCAL SEARCH
    # ══════════════════════════════════════════════════════════════
    
    def perturbation(asgn, strength=3):
        asgn = {d: list(asgn[d]) for d in doc_ids}
        
        for _ in range(strength):
            move = random.randint(1, 3)
            
            if move == 1:
                did = random.choice(doc_ids)
                seq = asgn[did]
                if len(seq) >= 2:
                    i, j = random.sample(range(len(seq)), 2)
                    seq[i], seq[j] = seq[j], seq[i]
                    
            elif move == 2:
                fd = random.choice(doc_ids)
                if not asgn[fd]: continue
                i = random.randint(0, len(asgn[fd])-1)
                pid = asgn[fd][i]
                compat = [d for d in doc_ids if d != fd and can_treat(doc_role[d], pm[pid]['spec'])]
                if not compat: continue
                td = random.choice(compat)
                ins = random.randint(0, len(asgn[td]))
                asgn[fd].pop(i)
                asgn[td].insert(ins, pid)
                
            elif move == 3:
                did = random.choice(doc_ids)
                seq = asgn[did]
                if len(seq) >= 4:
                    i = random.randint(0, len(seq)-4)
                    segment = seq[i:i+4]
                    random.shuffle(segment)
                    seq[i:i+4] = segment
        
        return asgn

    def iterated_local_search(asgn, iterations=50, time_limit=30):
        start_t = time.time()
        best = {d: list(asgn[d]) for d in doc_ids}
        best_risk = total_risk(best)
        current = {d: list(best[d]) for d in doc_ids}
        
        for i in range(iterations):
            if time.time() - start_t > time_limit:
                break
            
            strength = 2 + (i % 4)
            candidate = perturbation(current, strength)
            candidate = local_search_fast(candidate, max_iters=3)
            cand_risk = total_risk(candidate)
            
            if cand_risk < best_risk:
                best = {d: list(candidate[d]) for d in doc_ids}
                best_risk = cand_risk
                current = {d: list(best[d]) for d in doc_ids}
            elif random.random() < 0.1:
                current = {d: list(candidate[d]) for d in doc_ids}
        
        return best

    # ══════════════════════════════════════════════════════════════
    # VARIABLE NEIGHBORHOOD SEARCH
    # ══════════════════════════════════════════════════════════════
    
    def vns(asgn, time_limit=30):
        start_t = time.time()
        best = {d: list(asgn[d]) for d in doc_ids}
        best_risk = total_risk(best)
        
        neighborhoods = [1, 2, 3, 4, 5]
        
        while time.time() - start_t < time_limit:
            improved = False
            
            for k in neighborhoods:
                if time.time() - start_t > time_limit:
                    break
                
                candidate = perturbation(best, strength=k)
                candidate = local_search_fast(candidate, max_iters=3)
                cand_risk = total_risk(candidate)
                
                if cand_risk < best_risk:
                    best = {d: list(candidate[d]) for d in doc_ids}
                    best_risk = cand_risk
                    improved = True
                    break
            
            if not improved:
                break
        
        return best

    # ══════════════════════════════════════════════════════════════
    # LARGE NEIGHBORHOOD SEARCH (LNS)
    # ══════════════════════════════════════════════════════════════
    
    def lns(asgn, iterations=30, destroy_pct=0.2):
        best = {d: list(asgn[d]) for d in doc_ids}
        best_risk = total_risk(best)
        
        for _ in range(iterations):
            current = {d: list(best[d]) for d in doc_ids}
            
            # Destroy: remove random patients
            all_pids = []
            for did in doc_ids:
                all_pids.extend([(did, i, current[did][i]) for i in range(len(current[did]))])
            
            num_destroy = max(1, int(len(all_pids) * destroy_pct))
            to_remove = random.sample(all_pids, min(num_destroy, len(all_pids)))
            
            removed = []
            for did, idx, pid in sorted(to_remove, key=lambda x: -x[1]):
                if idx < len(current[did]) and current[did][idx] == pid:
                    current[did].pop(idx)
                    removed.append(pid)
            
            # Repair: reinsert with best position
            random.shuffle(removed)
            for pid in removed:
                p = pm[pid]
                best_insert_risk = float('inf')
                best_doc = None
                best_pos = 0
                
                for doc in DOCTORS:
                    if not can_treat(doc['role'], p['spec']):
                        continue
                    
                    seq = current[doc['id']]
                    positions = [0, len(seq)]
                    if len(seq) > 2:
                        positions += random.sample(range(1, len(seq)), min(5, len(seq)-1))
                    
                    for pos in positions:
                        seq.insert(pos, pid)
                        r = total_risk(current)
                        if r < best_insert_risk:
                            best_insert_risk = r
                            best_doc = doc['id']
                            best_pos = pos
                        seq.pop(pos)
                
                if best_doc:
                    current[best_doc].insert(best_pos, pid)
            
            cur_risk = total_risk(current)
            if cur_risk < best_risk:
                best = {d: list(current[d]) for d in doc_ids}
                best_risk = cur_risk
        
        return best

    # ══════════════════════════════════════════════════════════════
    # MAIN EXECUTION
    # ══════════════════════════════════════════════════════════════
    
    print(f"{'='*60}")
    print(f"MAXIMUM POWER OPTIMIZATION - {n} patients")
    print(f"{'='*60}")
    
    # Scale parameters by problem size
    if n <= 50:
        ls_time, sa_iters, sa_runs = 20, 10000, 4
    elif n <= 100:
        ls_time, sa_iters, sa_runs = 15, 6000, 3
    elif n <= 200:
        ls_time, sa_iters, sa_runs = 12, 4000, 3
    elif n <= 400:
        ls_time, sa_iters, sa_runs = 10, 3000, 2
    else:
        ls_time, sa_iters, sa_runs = 8, 2000, 2
    
    best_asgn, best_r = None, float('inf')
    candidates = []

    # ─── PHASE 1: Generate Initial Solutions ───
    print("\n[Phase 1] Generating initial solutions...")
    
    formulas = [
        lambda p, t: p['severity'] / p['duration'],
        lambda p, t: p['severity']**2 / p['duration'],
        lambda p, t: (p['severity']*(t-p['arrival']+1))/p['duration'],
        lambda p, t: (p['severity']**2*(t-p['arrival']+1))/p['duration'],
        lambda p, t: p['severity']*(t-p['arrival']+1),
        lambda p, t: p['severity']**2*(t-p['arrival']+1),
        lambda p, t: p['severity']**3 / p['duration'],
        lambda p, t: p['severity']**1.5 / p['duration'],
        lambda p, t: p['severity'] / (p['duration']**0.5),
        lambda p, t: (p['severity']*(t-p['arrival']+1)**2)/p['duration'],
        lambda p, t: p['severity']**2 / (p['duration']**0.5),
        lambda p, t: p['severity']**1.5 * (t-p['arrival']+1) / p['duration'],
    ]
    
    for f in formulas:
        for dyn in [True, False]:
            a = greedy(f, dynamic_g=dyn)
            r = total_risk(a)
            candidates.append((r, {d: list(a[d]) for d in doc_ids}))
            if r < best_r:
                best_r = r
    
    print(f"  Greedy (24 variants): best = {best_r}")
    
    for v in range(4):
        a = wspt_assignment(v)
        r = total_risk(a)
        candidates.append((r, {d: list(a[d]) for d in doc_ids}))
        if r < best_r:
            best_r = r
    
    print(f"  WSPT (4 variants): best = {best_r}")
    
    if n <= 120:
        sort_keys = [
            lambda p: (-p['severity'], p['arrival']),
            lambda p: (-p['severity']/p['duration'], p['arrival']),
            lambda p: (-p['severity']**2/p['duration'], p['arrival']),
            lambda p: (p['arrival'], -p['severity']),
        ]
        for sk in sort_keys:
            a = insertion_heuristic(sk)
            r = total_risk(a)
            candidates.append((r, {d: list(a[d]) for d in doc_ids}))
            if r < best_r:
                best_r = r
        print(f"  Insertion (4 variants): best = {best_r}")
    
    candidates.sort(key=lambda x: x[0])
    top_candidates = [c[1] for c in candidates[:5]]
    best_asgn = {d: list(top_candidates[0][d]) for d in doc_ids}
    best_r = total_risk(best_asgn)
    print(f"  Top candidate: {best_r}")

    # ─── PHASE 2: Local Search ───
    print("\n[Phase 2] Local search optimization...")
    
    for i, cand in enumerate(top_candidates[:3]):
        improved = local_search_full(cand, time_limit=ls_time)
        r = total_risk(improved)
        if r < best_r:
            best_asgn = improved
            best_r = r
            print(f"  Candidate {i+1} improved to: {r}")
    
    print(f"  After local search: {best_r}")

    # ─── PHASE 3: Simulated Annealing ───
    print("\n[Phase 3] Simulated Annealing...")
    
    sa_temps = [800, 600, 1000]
    for temp in sa_temps[:sa_runs]:
        result = simulated_annealing(best_asgn, iterations=sa_iters, temp=temp)
        result = local_search_fast(result, max_iters=5)
        r = total_risk(result)
        if r < best_r:
            best_asgn = result
            best_r = r
            print(f"  SA improved to: {r}")
    
    print(f"  After SA: {best_r}")

    # ─── PHASE 4: Large Neighborhood Search ───
    print("\n[Phase 4] Large Neighborhood Search...")
    
    lns_iters = 50 if n <= 100 else (30 if n <= 200 else 20)
    result = lns(best_asgn, iterations=lns_iters, destroy_pct=0.15)
    r = total_risk(result)
    if r < best_r:
        best_asgn = result
        best_r = r
        print(f"  LNS improved to: {r}")
    
    print(f"  After LNS: {best_r}")

    # ─── PHASE 5: Iterated Local Search ───
    print("\n[Phase 5] Iterated Local Search...")
    
    ils_time = 15 if n <= 100 else (12 if n <= 200 else 8)
    ils_iters = 80 if n <= 100 else (40 if n <= 200 else 25)
    
    result = iterated_local_search(best_asgn, iterations=ils_iters, time_limit=ils_time)
    r = total_risk(result)
    if r < best_r:
        best_asgn = result
        best_r = r
        print(f"  ILS improved to: {r}")
    
    print(f"  After ILS: {best_r}")

    # ─── PHASE 6: VNS ───
    print("\n[Phase 6] Variable Neighborhood Search...")
    
    vns_time = 12 if n <= 100 else (8 if n <= 200 else 6)
    result = vns(best_asgn, time_limit=vns_time)
    r = total_risk(result)
    if r < best_r:
        best_asgn = result
        best_r = r
        print(f"  VNS improved to: {r}")
    
    print(f"  After VNS: {best_r}")

    # ─── PHASE 7: Final Polish ───
    print("\n[Phase 7] Final polish...")
    
    for restart in range(2):
        result = simulated_annealing(best_asgn, iterations=sa_iters//2, temp=400)
        result = local_search_fast(result, max_iters=5)
        r = total_risk(result)
        if r < best_r:
            best_asgn = result
            best_r = r
            print(f"  Restart {restart+1} improved to: {r}")
    
    best_asgn = local_search_full(best_asgn, time_limit=ls_time)
    best_r = total_risk(best_asgn)
    print(f"  Final: {best_r}")

    # ══════════════════════════════════════════════════════════════
    # OUTPUT
    # ══════════════════════════════════════════════════════════════
    
    elapsed = time.time() - START_TIME
    treatments = build_treatments(best_asgn)
    output = {"treatments": treatments, "estimated_total_risk": best_r}
    
    with open(output_json, 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"\n{'='*60}")
    print(f"FINAL RISK SCORE: {best_r}")
    print(f"Total Patients  : {len(treatments)}")
    print(f"Time Elapsed    : {elapsed:.1f}s")
    print(f"Saved to        : {output_json}")
    print(f"{'='*60}")

if __name__ == "__main__":
    random.seed(42)
    csv_file  = sys.argv[1] if len(sys.argv) > 1 else 'patients.csv'
    json_file = sys.argv[2] if len(sys.argv) > 2 else 'submission.json'
    solve(csv_file, json_file)