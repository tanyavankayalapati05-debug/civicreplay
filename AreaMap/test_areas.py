import json
import unittest
from areas import grid,summarize

class AreaTests(unittest.TestCase):
    def test_dallas(self):
        self.assertEqual(grid('dallas',{'lat_long_location':'(32.781,-96.799)'}),(1639,-4840))

    def test_chicago(self):
        self.assertEqual(grid('chicago',{'latitude':'41.885','longitude':'-87.631'}),(2094,-4382))

    def test_missing_and_bad(self):
        for row in [{},{'lat_long_location':'(,)'},{'lat_long_location':'(0,0)'},{'lat_long_location':'(nan,inf)'}]:
            self.assertIsNone(grid('dallas',row))

    def test_duplicates_and_privacy(self):
        ids=['sample'+str(i) for i in range(5)]
        def fetch(params,source):
            self.assertNotIn('address',params['$select'])
            rows=[dict(sr_number=k,latitude=41.88123 if i<3 else 41.923,longitude=-87.6321) for i,k in enumerate(ids)]
            return rows+rows
        report=summarize('chicago',ids,fetch)
        self.assertEqual(report['located'],5)
        self.assertEqual([x['count'] for x in report['cells']],[3])
        for text in ('sample','41.88123','-87.6321'):
            self.assertNotIn(text,json.dumps(report))

    def test_conflicting_points(self):
        def fetch(params,source):
            return [dict(service_request_number='a',lat_long_location=v) for v in ['(32.75,-96.8)','(32.91,-96.8)']]
        self.assertEqual(summarize('dallas',['a'],fetch)['located'],0)

class ComparisonTests(unittest.TestCase):
    def test_small_groups_suppressed_at_each_endpoint(self):
        from unittest.mock import patch
        ids=list('abcde')
        def fetch(params,source):
            return [dict(sr_number=k,latitude=41.89,longitude=-87.63) for k in ids]
        frames=[({'run':1},{k:'Light' for k in ids[:2]}),
                ({'run':2},{k:'Light' if k in 'abc' else 'Road' for k in ids})]
        with patch('labels.label_cells'):
            report=summarize('chicago',ids,fetch,frames)
        self.assertEqual(report['cells'][0]['series'],[{'total':None,'issues':{}},{'total':5,'issues':{'Light':3}}])
        self.assertNotIn('Road',json.dumps(report))

    def test_boundary_shapes(self):
        from labels import polygons,contains
        ring=[[0,0],[0,1],[1,1],[1,0],[0,0]]
        for shape,coords in [('Polygon',[ring]),('MultiPolygon',[[ring]])]:
            data={'features':[{'geometry':{'type':shape,'coordinates':coords},'properties':{'community':'EXAMPLE'}}]}
            bounds,rings,name=next(polygons(data,'community'))
            self.assertTrue(contains(rings[0],.5,.5))
            self.assertFalse(contains(rings[0],5,5))
            self.assertEqual(name,'Example')

    def test_label_failure_does_not_drop_counts(self):
        from unittest.mock import patch
        def fetch(params,source):
            return [dict(sr_number=k,latitude=41.89,longitude=-87.63) for k in 'abc']
        with patch('labels.label_cells',side_effect=TimeoutError):
            r=summarize('chicago',list('abc'),fetch,[({'run':1},dict.fromkeys('abc','Street'))])
        self.assertEqual(r['cells'][0]['series'][0]['total'],3)
