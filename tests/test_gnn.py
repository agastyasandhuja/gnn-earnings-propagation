import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from gnn import fit_predict, inputs

class GNNTests(unittest.TestCase):
    def test_typed_neighbor_means_and_isolates(self):
        row={'history':0.,'market':0.,'reaction':2.,'forward':1,'backward':1,'peer_in_degree':4,'peer_out_degree':2}
        self.assertEqual(inputs(row)[3:], [0.5,1.0])
        row.update(forward=0,backward=0,peer_in_degree=0,peer_out_degree=0)
        self.assertEqual(inputs(row)[3:], [0.,0.])

    def test_graph_change_affects_output_without_using_test_label(self):
        rows=[]
        for i in range(80):
            linked=i%2; shock=(i-40)/40
            rows.append({'history':0.,'market':0.,'reaction':shock,'forward':linked,'backward':0,'peer_in_degree':1,'peer_out_degree':0,'y':linked*shock})
        test=dict(rows[71], reaction=1.0, forward=1)
        prediction=fit_predict(rows,[test],epochs=150)[0]
        no_link=fit_predict(rows,[dict(test,forward=0)],epochs=150)[0]
        changed_label=fit_predict(rows,[dict(test,y=999)],epochs=150)[0]
        self.assertGreater(abs(prediction-no_link),0.02)
        self.assertEqual(prediction,changed_label)

    def test_training_improves_loss_and_is_deterministic(self):
        rows=[]
        for i in range(80):
            shock=(i-40)/40
            rows.append({'history':shock*.1,'market':0.,'reaction':shock,'forward':1,'backward':0,'peer_in_degree':1,'peer_out_degree':0,'y':2*shock})
        before=fit_predict(rows,rows,epochs=0)
        after=fit_predict(rows,rows,epochs=100)
        loss=lambda values:sum((x-r['y'])**2 for x,r in zip(values,rows))
        self.assertLess(loss(after),loss(before)*0.2)
        self.assertEqual(after,fit_predict(rows,rows,epochs=100))

if __name__=='__main__': unittest.main()
