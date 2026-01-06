from hdf5handler import hdf5


def wrongTable():
    HD=hdf5.CLASS_hdf5_handler()
    feile='/data/python/a323/material_properties/a323_aug_19.hdf5'
    res = HD.openFile(feile, t_mode='r')
    if res.ok==False:
        print(res.message)
        return    
        
    print('')

    dt = 'tensile'
    data_object = HD.getDataByType(dt)
    sout = ''
    if data_object.ok == False:
        sout += data_object.message
    else:
        no_records = str(len(data_object.data))
        sout += no_records + ' records'
    print(str(sout))
    HD.closeFile()         
    


wrongTable()
