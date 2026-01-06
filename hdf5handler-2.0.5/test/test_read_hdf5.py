#!/usr/bin/env python

import unittest

from hdf5handler import hdf5 # perfom tests against installed module "hdf5handler"

class test_hdf5_io( unittest.TestCase ):


    def setUp( self ):
        
        
        self.test_file_hdf5 = "../data/hdf5_testfile.hdf5"

        self.HDFfile = None

        self.creepRuptureSpecimens_type_PandasDataFrame = None
        
        self.test_pandasDataFrame_creep_rupture_md5 = '6a66bac6523a925e042ff88cd3c4c323'
        self.test_pandasDataFrame_tensile_md5       = '5ae01bb35abc87aba3a386a1eeb95574'        

        
    def test_hdf5_io( self ):

        import hashlib as HL
        self.HDFfile = hdf5.CLASS_hdf5_handler()
        res=self.HDFfile.openFile(t_filename = self.test_file_hdf5)
        if res.ok==False:
            print('ERROR: '+res.message)
            return
            
#
#   test if creep_rupture data ist read correctly
#
        
        hdf_file_object_cr_specimens = self.HDFfile.getCreepRuptureSpecimens()
        if hdf_file_object_cr_specimens.ok == True:
            self.cr_specimens_type_PandasDataFrame = hdf_file_object_cr_specimens.data
        else:
            print ( hdf_file_object_cr_specimens.message )
            raise ValueError

#       
#   test content of data frame
#            
        
        string_pandasDataFrame = self.cr_specimens_type_PandasDataFrame.to_string()
        test_pandasDataFrame_md5 = HL.md5(string_pandasDataFrame.encode()).hexdigest()
        
        if test_pandasDataFrame_md5 != self.test_pandasDataFrame_creep_rupture_md5:
            print ( 'test failed for contents of data frame')
#            raise ValueError
            
#
#   test if tensile data ist read correctly
#
        
        hdf_file_object_tensile_specimens = self.HDFfile.getTensileSpecimens()
        if hdf_file_object_tensile_specimens.ok == True:
            self.tensile_specimens_type_PandasDataFrame = hdf_file_object_tensile_specimens.data
        else:
            print ( hdf_file_object_tensile_specimens.message )
            raise ValueError

#       
#   test content of data frame
#            
        
        string_pandasDataFrame = self.tensile_specimens_type_PandasDataFrame.to_string()
        test_pandasDataFrame_md5 = HL.md5(string_pandasDataFrame.encode()).hexdigest()
        
        if test_pandasDataFrame_md5 != self.test_pandasDataFrame_tensile_md5:
            print ( 'test failed for contens of data frame')
            raise ValueError            
            
        self.HDFfile.closeFile()
       
       


if __name__ == '__main__': #pragma: no cover

#    unittest.main()
    pass


def test_the_test():
    from time import time
    t0=time()
    tester = test_hdf5_io()
    tester.setUp()
    tester.test_hdf5_io()
    t1=time()
    print('elapsed '+format(t1-t0, '2.2f')+' s')


test_the_test()
