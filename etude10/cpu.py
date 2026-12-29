"""Measured CPU experiment on actual learned classifiers. Not chat inference."""
import os
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[k]='1'
import sys,json,time,copy,random,statistics as st
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from protocole import *
import numpy as np, sklearn
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
import entrainer
SEED=81703
TEMPS=[1.,.4,.7,1.4,2.,3.]
def features(prompt):
    # Existing parser resolves subject. Preserve the signed numeric distance.
    desc,letter=entrainer.parse(prompt)
    lines=prompt.splitlines()[1:]
    vals={l.split(' | ')[0]:int(l.rsplit(' ',1)[1]) for l in lines}
    return desc+' signed '+str(vals['?']-vals[letter]).replace('-','neg'),letter

def quantized(model,bits):
    replica=copy.deepcopy(model)
    tensors=replica.coefs_ if hasattr(replica,'coefs_') else [replica.coef_]
    biases=replica.intercepts_ if hasattr(replica,'intercepts_') else [replica.intercept_]
    before=[t.copy() for t in tensors]
    if bits<64:
        for t in tensors:
            levels=2**(bits-1)-1
            scale=float(abs(t).max())/levels
            if scale:t[:]=np.clip(np.rint(t/scale),-levels,levels).astype(np.int8)*scale
    return replica,dict(bits=bits,weight_id=digest([t.tolist() for t in tensors+biases]),
                  changed=sum(int((t!=u).sum()) for t,u in zip(before,tensors)),
                  max_levels=max(len(np.unique(t)) for t in tensors))
