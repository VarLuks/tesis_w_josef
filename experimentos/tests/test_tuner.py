from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from tuner.common import (REPO, LabError, checked_identifier, digest, exclusive_lock,
                          load_config, root_path, run_process, write_json)
from tuner.optimizer import Search, normalize, objective, validate_candidate
from tuner.runner import Session, baseline_for, make_plan, simulated_result
from tuner.sqlserver import SqlServer
from tuner.ycsb import parse_output, properties


def config(root):
    cfg=json.loads((REPO/'experimentos/configuracion/base.json').read_text(encoding='utf8'))
    cfg['root']=str(root)
    write_json(root/'tesis-energy-lab.json',{'application':'tesis-energy-lab','profile':'desarrollo'})
    return cfg


class ConfigAndIsolation(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.cfg=config(self.root)
    def tearDown(self):self.tmp.cleanup()
    def test_default_instance_rejected_before_connection(self):
        self.cfg['sql']['instance']='MSSQLSERVER'
        path=self.root/'config.json';write_json(path,self.cfg)
        with self.assertRaises(LabError):load_config(path)
    def test_development_never_connects(self):
        with patch.dict(sys.modules,{'pyodbc':Mock()}) as modules:
            with self.assertRaises(LabError):SqlServer(self.cfg)
            modules['pyodbc'].connect.assert_not_called()
    def test_other_database_rejected(self):
        self.cfg['sql']['database']='master';path=self.root/'config.json';write_json(path,self.cfg)
        with self.assertRaises(LabError):load_config(path)
    def test_invalid_identifier(self):
        for name in ['master]; DROP DATABASE x;--','x y','a\nb','a/b']:
            with self.subTest(name=name),self.assertRaises(LabError):checked_identifier(name)
    def test_nonpositive_work_rejected(self):
        self.cfg['workload']['operations']=0;path=self.root/'config.json';write_json(path,self.cfg)
        with self.assertRaises(LabError):load_config(path)
    def test_local_root_requires_marker(self):
        (self.root/'tesis-energy-lab.json').unlink();path=self.root/'config.json';write_json(path,self.cfg)
        with self.assertRaises(LabError):load_config(path)
    def test_root_profile_cannot_be_switched(self):
        self.cfg['profile']='servidor';path=self.root/'config.json';write_json(path,self.cfg)
        with self.assertRaises(LabError):load_config(path)
    def test_two_sessions_cannot_overlap(self):
        with exclusive_lock(self.root):
            with self.assertRaises(LabError):
                with exclusive_lock(self.root):pass
        with exclusive_lock(self.root):pass
    def test_atomic_json_roundtrip(self):
        path=self.root/'state.json';write_json(path,{'n':1});write_json(path,{'n':2})
        self.assertEqual(json.loads(path.read_text())['n'],2)
        self.assertEqual(list(self.root.glob('*.tmp')),[])
    def test_timeout_terminates_process(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            run_process([sys.executable,'-c','import time; time.sleep(30)'],self.root/'process.log',.2)
    def test_outputs_can_be_outside_runtime_without_moving_tools(self):
        with tempfile.TemporaryDirectory() as output:
            self.cfg['results_dir']=output
            expected=Path(output).resolve()/'corrida_01'/'result.json'
            for kind in ('simulaciones','resultados'):
                self.assertEqual(root_path(self.cfg,kind,'corrida_01','result.json'),expected)
            self.assertEqual(root_path(self.cfg,'herramientas'),self.root/'herramientas')
            write_json(expected,{'status':'complete'})
            from tuner.runner import summarize
            write_json(expected,{'status':'complete','synthetic':True,'task_id':'x','kind':'search',
                       'workload':'C','repetition':1,'joules_per_operation':1,'throughput':100,
                       'candidate':{},'p95_us':{'READ':1}})
            report=summarize(self.cfg,Path(output))
            self.assertTrue(Path(report['csv']).exists())
    def test_output_path_cannot_escape_configured_directory(self):
        self.cfg['results_dir']=str(self.root/'salidas')
        with self.assertRaises(LabError):root_path(self.cfg,'simulaciones','..','archivo.json')
    def test_relative_output_directory_is_rejected(self):
        self.cfg['results_dir']='Resultados';path=self.root/'config.json';write_json(path,self.cfg)
        with self.assertRaises(LabError):load_config(path)


class Metrics(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.cfg=config(self.root)
    def tearDown(self):self.tmp.cleanup()
    def parse(self,text):
        path=self.root/'ycsb.log';path.write_text(text,encoding='utf8');return parse_output(path)
    def test_point_workload_counts(self):
        value=self.parse('[OVERALL], RunTime(ms), 100\n[READ], Operations, 95\n[READ], Return=OK, 95\n[READ], 95thPercentileLatency(us), 500\n[UPDATE], Operations, 5\n[UPDATE], Return=OK, 5\n[UPDATE], 95thPercentileLatency(us), 700\n')
        self.assertEqual(value['logical_operations'],100)
    def test_rmw_not_double_counted(self):
        value=self.parse('[OVERALL], RunTime(ms), 100\n[READ], Operations, 100\n[UPDATE], Operations, 50\n[READ-MODIFY-WRITE], Operations, 50\n[READ], Return=OK, 100\n[UPDATE], Return=OK, 50\n[READ], 95thPercentileLatency(us), 500\n[UPDATE], 95thPercentileLatency(us), 500\n[READ-MODIFY-WRITE], 95thPercentileLatency(us), 900\n')
        self.assertEqual(value['logical_operations'],100)
    def test_failed_reads_are_not_savings(self):
        with self.assertRaises(LabError):self.parse('[OVERALL], RunTime(ms), 100\n[READ], Operations, 100\n[READ], Return=NOT_FOUND, 2\n[READ], 95thPercentileLatency(us), 10\n')
    def test_missing_export_rejected(self):
        with self.assertRaises(LabError):self.parse('1000 operations/sec\n')
    def test_missing_percentiles_rejected(self):
        with self.assertRaises(LabError):self.parse('[OVERALL], RunTime(ms), 100\n[READ], Operations, 1\n')
    def test_cleanup_is_not_service_latency(self):
        value=self.parse('[OVERALL], RunTime(ms), 100\n[READ], Operations, 1\n[READ], Return=OK, 1\n[READ], 95thPercentileLatency(us), 20\n[CLEANUP], Operations, 1\n[CLEANUP], 95thPercentileLatency(us), 1000000\n')
        self.assertEqual(value['p95_us'],{'READ':20})
    def test_partial_service_percentiles_rejected(self):
        with self.assertRaises(LabError):
            self.parse('[OVERALL], RunTime(ms), 100\n[READ], Operations, 1\n[READ], Return=OK, 1\n[READ], 95thPercentileLatency(us), 20\n[UPDATE], Operations, 1\n[UPDATE], Return=OK, 1\n')
    def test_unverified_success_count_rejected(self):
        with self.assertRaises(LabError):self.parse('[OVERALL], RunTime(ms), 100\n[READ], Operations, 10\n[READ], Return=OK, 9\n[READ], 95thPercentileLatency(us), 20\n')
    def test_jdbc_uses_real_property_names(self):
        value=properties(self.cfg,'C',100,10)
        self.assertIn('db.url',value);self.assertIn('db.driver',value)
        self.assertNotIn('jdbc.url',value)
        self.assertIn('integratedSecurity=true;',value['db.url'])
    def test_insert_start_follows_warmup_rows(self):
        value=properties(self.cfg,'D',100123,1000)
        # CoreWorkload starts transaction inserts at recordcount automatically.
        # insertstart also shifts the read range and must stay at zero.
        self.assertEqual(value['insertstart'],0)
        self.assertEqual(value['recordcount'],100123)
    def test_e_and_f_semantics(self):
        e=properties(self.cfg,'E',100,10);f=properties(self.cfg,'F',100,10)
        self.assertEqual(e['scanproportion'],.95);self.assertEqual(e['maxscanlength'],100)
        self.assertEqual(f['readmodifywriteproportion'],.5);self.assertEqual(f['updateproportion'],0)
    def row(self,e=1,t=100,p=None):
        return {'status':'complete','joules_per_operation':e,'throughput':t,'p95_us':p or {'READ':100,'UPDATE':100}}
    def test_fitness_geometric_workload_normalization(self):
        score=objective({'A':self.row(.5),'B':self.row(2)}, {'A':self.row(),'B':self.row()},self.cfg)
        self.assertAlmostEqual(score['score'],1.0)
    def test_tail_regression_cannot_hide_in_average(self):
        score=objective({'A':self.row(.8,p={'READ':50,'UPDATE':150})},{'A':self.row()},self.cfg)
        self.assertFalse(score['feasible'])
        self.assertEqual(score['violations'][0]['metric'],'p95_UPDATE')
    def test_missing_workload_rejected(self):
        with self.assertRaises(LabError):objective({'A':self.row()},{'A':self.row(),'B':self.row()},self.cfg)
    def test_zero_energy_rejected(self):
        with self.assertRaises(LabError):objective({'A':self.row(0)},{'A':self.row()},self.cfg)


class EvolutionAndResume(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.cfg=config(self.root)
        self.cfg['search']['active_genes']=['max_server_memory_mb','max_degree_of_parallelism']
        self.base=baseline_for(self.cfg,True);self.cfg['baseline']=self.base
    def tearDown(self):self.tmp.cleanup()
    def fit(self,c):return {'score':abs(c['max_server_memory_mb']-4096)+1,'feasible':True,'violations':[]}
    def test_checkpoint_preserves_next_proposal(self):
        search=Search(self.cfg,self.base)
        for _ in range(4):
            c=search.ask();search.tell(c,self.fit(c))
        state=json.loads(json.dumps(search.state()))
        resumed=Search(self.cfg,self.base,state=state)
        self.assertEqual(search.ask(),resumed.ask())
    def test_finite_space_exhaustion(self):
        search=Search(self.cfg,self.base,method='aleatorio');seen=[]
        for _ in range(30):
            c=search.ask()
            if c is None:break
            self.assertNotIn(c,seen);seen.append(c);search.tell(c,self.fit(c))
        self.assertEqual(len(seen),9);self.assertIsNone(search.ask())
    def test_wrong_method_checkpoint_rejected(self):
        s=Search(self.cfg,self.base)
        with self.assertRaises(LabError):Search(self.cfg,self.base,'aleatorio',state=s.state())
    def test_serial_threshold_canonicalization(self):
        c=dict(self.base,max_degree_of_parallelism=1,cost_threshold_for_parallelism=50)
        self.assertEqual(normalize(c,self.cfg)['cost_threshold_for_parallelism'],self.base['cost_threshold_for_parallelism'])
    def test_memory_and_affinity_validation(self):
        with self.assertRaises(LabError):validate_candidate(dict(self.base,max_server_memory_mb=8192),self.cfg,8192)
        with self.assertRaises(LabError):validate_candidate(dict(self.base,affinity='inventada'),self.cfg)
    def test_ofat_shared_baseline_and_coverage(self):
        plan=make_plan(self.cfg,'ofat',list('ABCDEF'),3,True)
        candidates={digest(t['candidate']) for t in plan['tasks']}
        self.assertEqual(len(candidates),5)
        self.assertEqual(len(plan['tasks']),5*6*3)
    def test_completed_task_not_repeated(self):
        task={'task_id':'a','candidate':self.base,'workload':'C','repetition':1}
        with Session(self.cfg,self.root/'campaign',True) as session:
            a=session.run(task);b=session.run(task)
        self.assertEqual(a,b)
        self.assertEqual(len(list((self.root/'campaign/a').glob('intento_*'))),1)
    def test_failed_attempt_is_kept_and_retry_is_explicit(self):
        task={'task_id':'a','candidate':self.base,'workload':'C','repetition':1}
        with Session(self.cfg,self.root/'campaign',True) as session:
            with patch('tuner.runner.simulated_result',side_effect=RuntimeError('fallo controlado')):
                with self.assertRaises(RuntimeError):session.run(task)
            with self.assertRaises(LabError):session.run(task)
            result=session.run(task,retry_failed=True)
        self.assertTrue((self.root/'campaign/a/intento_001/failure.json').exists())
        self.assertTrue(result['synthetic'])
        self.assertEqual(len(list((self.root/'campaign/a').glob('intento_*'))),2)
    def test_different_task_cannot_reuse_same_id(self):
        task={'task_id':'a','candidate':self.base,'workload':'C','repetition':1}
        with Session(self.cfg,self.root/'campaign',True) as session:
            session.run(task)
            with self.assertRaises(LabError):session.run(dict(task,workload='A'))
    def test_campaign_cannot_resume_with_different_work(self):
        with Session(self.cfg,self.root/'campaign',True):pass
        changed=copy.deepcopy(self.cfg);changed['workload']['operations']+=1
        with self.assertRaises(LabError):
            with Session(changed,self.root/'campaign',True):pass
    def test_real_session_restores_options_on_failure(self):
        cfg=copy.deepcopy(self.cfg);cfg['profile']='servidor'
        fake=Mock();fake.version='17.0';fake.snapshot_options.return_value={'saved':True}
        with patch('tuner.runner.verify_sensor'),patch('tuner.runner.verify_tools'),patch('tuner.runner.dataset_info',return_value={'sql_version':'17.0'}),patch('tuner.runner.SqlServer',return_value=fake):
            with self.assertRaises(RuntimeError):
                with Session(cfg,self.root/'real',False):raise RuntimeError('interrupcion')
        fake.restore_options.assert_called_once_with({'saved':True});fake.close.assert_called_once()


class EnergyContract(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.cfg=config(self.root)
    def tearDown(self):self.tmp.cleanup()
    def tracker(self,mode='windows_emi',cpu_energy=.00001):
        from codecarbon.external.hardware import CPU
        cpu=CPU.__new__(CPU);cpu._mode=mode
        tracker=Mock();tracker._hardware=[cpu];tracker._start_time=None
        tracker.start.side_effect=lambda:setattr(tracker,'_start_time',1)
        def stop():
            import csv
            self.root.mkdir(exist_ok=True)
            with (self.root/'emissions.csv').open('w',newline='') as stream:
                w=csv.DictWriter(stream,fieldnames=['duration','energy_consumed','cpu_energy','ram_energy','gpu_energy']);w.writeheader();w.writerow({'duration':3,'energy_consumed':.00002,'cpu_energy':cpu_energy,'ram_energy':.00001,'gpu_energy':0})
        tracker.stop.side_effect=stop
        return tracker
    def test_hardware_adapter_and_kwh_conversion(self):
        from tuner.energy import Energy
        with patch('codecarbon.OfflineEmissionsTracker',return_value=self.tracker()):
            energy=Energy(self.cfg,self.root)
            try:
                energy.setup();energy.start();result=energy.stop()
            finally:energy.close()
        self.assertAlmostEqual(result['joules'],72)
        self.assertEqual(result['duration_seconds'],3)
        self.assertTrue(result['hardware_cpu'])
    def test_estimation_does_not_pass_hardware_policy(self):
        from tuner.energy import Energy
        with patch('codecarbon.OfflineEmissionsTracker',return_value=self.tracker('cpu_load')):
            energy=Energy(self.cfg,self.root)
            try:
                with self.assertRaises(LabError):energy.setup()
            finally:energy.close()
    def test_ram_energy_cannot_hide_frozen_cpu_counter(self):
        from tuner.energy import Energy
        with patch('codecarbon.OfflineEmissionsTracker',return_value=self.tracker(cpu_energy=0)):
            energy=Energy(self.cfg,self.root)
            try:
                energy.setup();energy.start()
                with self.assertRaises(LabError):energy.stop()
            finally:energy.close()


if __name__=='__main__':unittest.main()
