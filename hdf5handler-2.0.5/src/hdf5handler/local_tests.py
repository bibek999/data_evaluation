from hdf5 import CLASS_hdf5_handler
from lib.hdf5Aux import readBinaryFile
from ifwAux.Auxiliary import foo

from pathlib import Path

bd = Path('/home/slinn/python/DESA/hdf5aux/src/hdf5handler')


def crd_and_tensile():
    fn = '/home/slinn/python/DESA/hdf5aux/data/uA1_crd_tensile.hdf5'
    HD = CLASS_hdf5_handler(base_dir = bd)
    res = HD.openFile(fn) 
    if res.ok==False:
        print (res.message)
        return
    
    creep_rupture_data_object = HD.getCreepRuptureSpecimens()
    if creep_rupture_data_object.ok == False:
        print (creep_rupture_data_object.message)
        return
        
    my_crd_data = creep_rupture_data_object.data
    print('len: '+str(len(my_crd_data)))
    
    tensile_data_object = HD.getTensileSpecimens(temperature_kelvin = True)
    if tensile_data_object.ok == False:
        print (tensile_data_object.message)
        return    
        
    my_tensile_data = tensile_data_object.data
    print('len: '+str(len(my_tensile_data)))
    for index, d in my_tensile_data.iterrows():
        print('temp, uts: ', d['temperature'], d['rm'])

    

def scan3d_test():
    HD = CLASS_hdf5_handler(base_dir = bd)
    fnout = '/data/temp/kann_gleich_weg/scan3d.hdf5'
    HD.openFile(fnout, t_mode='w')
    
    from datetime import datetime
    ts = datetime.today().strftime('%Y-%m-%d')
    
    
    source_dir = '/data/temp/'
    
    fn = 'dissertation-thomas_S1-88.pdf'
    
    binny = readBinaryFile(source_dir + fn)
    
    hash = HD.writeBinaryData(t_binary_data = binny.binary_data,
                                       t_filename = fn, t_created_by = 'Josef Stalin' )    
    
    print('hashed name: ' + hash)
    
    s3d_image = { 'specimen' : 'awb6z73', 'specimen_index' : 2321, 
                    'section' : 'upper', 'filename' : 'dsc_1071.png', 'filename_hash' : hash, 'rotation_angle' : 160.0 }
    HD.writeDataset(foo(data_type = 'scan3d_image', data = [s3d_image]))
        
    s3d = { 'specimen' : 'awb6z73', 'specimen_index' : 2321, 
            'specimen_status' : 'broken', 
            'specimen_type' : 'round', 'section' : 'upper', 
            'person' : 'J. Stalin', 'date' : ts, 'comment' : 'no comment', 
            'testduration' : 128.0, 
            'evaluation_startposition' : 2.7, 'evaluation_endposition' : 13.1  }
            
    HD.writeDataset(foo(data_type = 'scan3d', data = [s3d]))

    
    
    HD.closeFile()


#    def writeBinaryData(self, t_binary_data = None, t_created_by = None, 
#                              t_filename = None, t_filename_hash = None):
#
#    hashed_name = HDF5.writeBinaryData(t_binary_data = binaryData.binary_data,
#                                               t_filename = original_file_name, t_created_by = args.author )
#            



scan3d_test()
#crd_and_tensile()


