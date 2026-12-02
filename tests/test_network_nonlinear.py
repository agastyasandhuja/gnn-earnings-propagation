import sys
from pathlib import Path
import numpy as np
import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from train_network_nonlinear import Network, normalize, batch


def test_single_customer_aggregation_agrees_and_backpropagates():
    torch.manual_seed(17)
    model=Network(2,3).double()
    focal=torch.tensor([[.2,.3],[.4,.5]],dtype=torch.float64)
    customer=torch.tensor([[1.,2.,3.],[4.,5.,6.]],dtype=torch.float64)
    owner=torch.tensor([0,1]); counts=torch.ones(2,dtype=torch.float64)
    a=model(focal,customer,owner,counts,True)
    b=model(focal,customer,owner,counts,False)
    assert torch.equal(a,b)
    a.square().mean().backward()
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters())


def test_aggregation_can_preserve_information_lost_by_mean():
    model=Network(1,1).double()
    with torch.no_grad():
        for p in model.parameters(): p.zero_()
        model.encoder[0].weight[0,0]=1
        model.encoder[2].weight[0,0]=1
        model.head[0].weight[0,1]=1
        model.head[2].weight[0,0]=1
    args=(torch.zeros((1,1),dtype=torch.float64),torch.tensor([[-1.],[1.]],dtype=torch.float64),
          torch.tensor([0,0]),torch.tensor([2.],dtype=torch.float64))
    assert model(*args,False).item()==0
    assert model(*args,True).item()>0


def test_training_only_normalization_and_unseen_sector():
    data=dict(focal=np.array([[1.,2.],[100.,200.]]),customer=np.array([[2.],[4.],[999.]]),
              focal_sector=np.array([1,99]),customer_sector=np.array([2,3,99]),offsets=np.array([0,2,3]))
    inputs,recipe=normalize(data,np.array([0]))
    assert recipe['sectors']==[1,2,3]
    assert recipe['focal']['mean']==[1.,2.]
    assert recipe['customer']['mean']==[3.]
    assert inputs['focal'][1,2:].sum()==0
    f,c,o,n=batch(inputs,data['offsets'],np.array([1,0]))
    assert o.tolist()==[0,1,1] and n.tolist()==[1,2]
    assert torch.equal(c[0],inputs['customer'][2])
