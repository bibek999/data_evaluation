from hdf5handler import hdf5


def test_write_bin():
#    HD = hdf5.CLASS_hdf5_handler(data_type_definition_file = '/home/slinn/python/DESA/hdf5aux/src/hdf5handler/config/dataTypeDefinition_default.txt')
#    HD.config_path = '/home/slinn/python/DESA/hdf5aux/src/hdf5handler/config/'

    HD = hdf5.CLASS_hdf5_handler()    

    fn = '/home/slinn/python/diverses/bin2hdf5/eiersch.hdf5'
    
    HD.openFile(fn, 'w')
    
    binfilename = '/home/slinn/air.jpg'
    bin_data = open(binfilename, 'rb').read()
    hashy = HD.writeBinaryData(t_binary_data = bin_data, t_filename = binfilename, t_created_by = 'Erwin Lindemann' )
    print('hash: '+hashy)
    
    binfilename = '/home/slinn/huhu.png'
    bin_data = open(binfilename, 'rb').read()
    HD.openFile(fn, 'w')
    hashy = HD.writeBinaryData(t_binary_data = bin_data, t_filename = binfilename, t_created_by = 'Erwin Lindemann' )
    print('hash: '+hashy)
    
    
    HD.closeFile()
    
    
def test_read_bin():
#    HD = hdf5.CLASS_hdf5_handler(data_type_definition_file = '/home/slinn/python/DESA/hdf5aux/src/hdf5handler/config/dataTypeDefinition_default.txt')    
#    HD.config_path = '/home/slinn/python/DESA/hdf5aux/src/hdf5handler/config/'
    
    HD = hdf5.CLASS_hdf5_handler()    
    fn = '/home/slinn/python/diverses/bin2hdf5/eiersch.hdf5'
    
    HD.openFile(fn, 'r')
#    res = HD.readBinaryData(t_filename = '/home/slinn/air.jpg')
#    res = HD.readBinaryData(t_filename_hash = 'bin_41c9918589c975165cbda74980ee437b')
#    res = HD.readBinaryData(t_filename_hash = 'bin_4820f8613e44dab8a1bfd2d528f6be22')    
    res = HD.readBinaryData(t_filename_hash = 'bin_4820f8613e44dab8a1bfd2d528f6be22')    
    
    
    if res.ok==True:
        open('/home/slinn/testenfeilen_scheise.jpg', 'wb').write(res.binary_data)
        print('ok')
        return
    print('scheise')
    print(res.message)
        
def list_binaries():
    HD = hdf5.CLASS_hdf5_handler()
    fn = '/home/slinn/python/diverses/bin2hdf5/eiersch.hdf5'
    HD.openFile(fn, 'r')
    resu = HD.listBinaries()
    print(str(resu))
    
    
def test_crd_data():
    fn = '/home/slinn/python/DESA/hdf5aux/data/toxi.hdf5'
    HD = hdf5.CLASS_hdf5_handler()
    res = HD.openFile(fn, 'r')
    if res.ok==False:
        print (res.message)
        return
    hdf_file_object_cr_specimens = HD.getCreepRuptureSpecimens()
    if hdf_file_object_cr_specimens.ok == True:
        cr_specimens_type_PandasDataFrame = hdf_file_object_cr_specimens.data
        dp1 = cr_specimens_type_PandasDataFrame.head(5).to_string()
        print (dp1)
    HD.closeFile()
    
    
    
def test_coeff():
    fn = '/home/slinn/python/DESA/hdf5aux/data/toxi.hdf5'
    HD = hdf5.CLASS_hdf5_handler()
#    res = HD.openFile(fn, 'r')
    res = HD.openFile(fn, 'a')
    if res.ok==False:
        print (res.message)
        return
    

    params = { 'c' : 20,  'b0' : 3.5,  'b1': -0.2,  'model' : 'wilshire', 'b2' : 1.6922E-19,  'n' : 5 }
    
                      
    res = HD.writeCoefficients(dataset_id = 'voll am Arsch!',  coeff = params)
    


    print (str(res))
                      
#    meta_data = dict_to_dataset(dataset_id = 'scheise-rechnung',  values = params)
#    res=HD.writeDataset( meta_data )
    
    
    HD.closeFile()
    

    

test_coeff()

#test_crd_data()

#list_binaries()
#test_write_bin()
#test_read_bin()
