#
# Interface HDF5-Container - DESA
#
# uses installable module "hdf5handler"
#


from hdf5handler import hdf5

class HDF5_interface():
    def __init__(self):
        self.HD=hdf5.CLASS_hdf5_handler()
    
    def readFile(self, t_filename):
        return self.HD.openFile(t_filename)
    
    def getRupturedSpecimens(self, **args):          
        return self.HD.getBrokenSpecimens(**args)
        
    def getUnbrokenSpecimens(self, **args):
        return self.HD.getUnbrokenSpecimens(**args)
        
    def getCreepRuptureSpecimens(self, **args):
        return self.HD.getCreepRuptureSpecimens(**args)

    def getTensileSpecimens(self, **args):
        return self.HD.getTensileSpecimens(**args)

    def close(self):
        self.HD.closeFile()
        
def testme():
    hendel  = HDF5_interface()
    fn = '/home/slinn/python/DESA/hdf5aux/data/hdf5_testfile.hdf5'
    hendel.readFile(fn)
    
    all_cr  = hendel.getCreepRuptureSpecimens().data
    broken  = hendel.getRupturedSpecimens().data
    unbroken = hendel.getUnbrokenSpecimens().data
    tensile = hendel.getTensileSpecimens().data
    
    hendel.close()

    print('all cr:   ' +str(len(all_cr))+' records')
    print('broken:   ' +str(len(broken))+' records')
    print('unbroken: ' +str(len(unbroken))+' records')
    print('tensile:  ' +str(len(tensile))+' records')
    

testme()
