from hdf5handler import hdf5
print (hdf5.__version__)


def condy():
    HD=hdf5.CLASS_hdf5_handler()
    fn='/home/slinn/python/a323/material_properties/a323_aug_18.hdf5'
    
    res = HD.openFile(fn, t_mode='r')
    if res.ok==False:
        print(res.message)
        return
        
    cond=["parent_index ==10", "parent_type == 'specimen'", "temperature >= 730"]
    cond=[]
    
    order_key='heat_rate'

    
#    data_object_ht = HD.getDataByType('heat_treatment', condition=cond, order_by=order_key, desc=False)
    data_object_ht = HD.getDataByType('heat_treatment', order_by=order_key, desc=False)
    if data_object_ht.ok==False:
        print(data_object_ht.message)
        return
    for d in data_object_ht.data:
        print(d)
        
    HD.closeFile()
        
        
def empty():
    HD=hdf5.CLASS_hdf5_handler()
    feile='/data/python/a323/material_properties/a323_aug_19.hdf5'
    res = HD.openFile(feile, t_mode='r')
    if res.ok==False:
        print(res.message)
        return    
        
    print('')
    dataTypes = HD.getListOfDataTypes()
    for dt in dataTypes:
        sout = dt+': '
        data_object = HD.getDataByType(dt)
        if data_object.ok == False:
            sout += data_object.message
        else:
            no_records = str(len(data_object.data))
            sout += no_records + ' records'
        print(str(sout))
    HD.closeFile()
        
        
def wrongTable():
    HD=hdf5.CLASS_hdf5_handler()
    feile='/data/python/a323/material_properties/a323_aug_19.hdf5'
    res = HD.openFile(feile, t_mode='r')
    if res.ok==False:
        print(res.message)
        return    
        
    print('')

    dt = 'tensile_scheise'
    data_object = HD.getDataByType(dt)
    sout = ''
    if data_object.ok == False:
        sout += data_object.message
    else:
        no_records = str(len(data_object.data))
        sout += no_records + ' records'
    print(str(sout))
    HD.closeFile()        
    
    
    
#wrongTable()    
