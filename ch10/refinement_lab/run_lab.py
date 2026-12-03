import json
import solver, refinement, fitness

if __name__=='__main__':
    print(json.dumps({'solver':solver.report(),'refinement':refinement.report(),
                      'controls':fitness.report()},indent=2,sort_keys=True))
