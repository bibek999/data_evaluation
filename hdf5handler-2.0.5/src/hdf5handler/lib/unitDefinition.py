#
# return dummy-data set for unit definition on hdf5-container
# must be replaced by "verified" data
#
#
from ifwAux.Auxiliary import foo


def getCreepRuptureUnits():
    data=[ {'id': 1, 'data_type' : 'creep_rupture', 'key' : 'stress', 'unit' : 'MPa'}, 
           {'id': 2, 'data_type' : 'creep_rupture', 'key' : 'temperature', 'unit' : 'degr. C'}, 
           {'id': 3, 'data_type' : 'creep_rupture', 'key' : 'time', 'unit' : 'h'}, 
           {'id': 4, 'data_type' : 'creep_rupture', 'key' : 'au', 'unit' : '%'}, 
           {'id': 5, 'data_type' : 'creep_rupture', 'key' : 'zu', 'unit' : '%'}
    ]
    return foo(data_type='units', data=data)
    
    
def getTensileUnits():
    data=[ {'id': 1, 'data_type' : 'tensile', 'key' : 'emod', 'unit' : 'GPa'}, 
           {'id': 2, 'data_type' : 'tensile', 'key' : 'temperature', 'unit' : 'degr. C'}, 
           {'id': 3, 'data_type' : 'tensile', 'key' : 'rp_02', 'unit' : 'MPa'}, 
           {'id': 4, 'data_type' : 'tensile', 'key' : 'rp_02', 'unit' : 'MPa'}, 
           {'id': 5, 'data_type' : 'tensile', 'key' : 'rp_05', 'unit' : 'MPa'}, 
           {'id': 6, 'data_type' : 'tensile', 'key' : 'rp_1', 'unit' : 'MPa'}, 
           {'id': 7, 'data_type' : 'tensile', 'key' : 'rm', 'unit' : 'MPa'}, 
           {'id': 8, 'data_type' : 'tensile', 'key' : 'au', 'unit' : '%'}, 
           {'id': 9, 'data_type' : 'tensile', 'key' : 'zu', 'unit' : '%'},
           {'id': 10, 'data_type' : 'tensile', 'key' : 'dedt_1', 'unit' : '%/min'},
           {'id': 11, 'data_type' : 'tensile', 'key' : 'dedt_2', 'unit' : '%/min'}
    ]
    return foo(data_type='units', data=data)    

