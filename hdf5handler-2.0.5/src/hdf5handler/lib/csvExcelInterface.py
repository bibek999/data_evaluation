from ifwAux.Auxiliary import foo, orderedlist, separatePathFileExtension

try:
    from lib.hdf5Aux import AuxThesaurus, getTableDefinition, checkMandatory
    
except:
    from hdf5handler.lib.hdf5Aux import AuxThesaurus, getTableDefinition, checkMandatory
    

from math import isnan

def parseHeader(t_header, thesaurus):
    '''
        Function analyse entries in header
        @param t_header (list)
        @param thesaurus (function call) for translation and check of validity
        @returns "foo"-object:
            .ok =True/False which indicates success
                True:  all entries recognized
                False: unknown entries in header
            .message: if ok=False, read message
            .translated_header (list) with keywords
    '''
    
    translated_header=[]
    error=''
    translation=''
    for entry in t_header:
        key=thesaurus(entry)
        if key==None:
            error += 'entry "{0}" not recognized\n'.format(entry)
        else:
            translation += 'entry "{0}" -> key {1}\n'.format(entry, key)
            translated_header.append(key)
    if error=='':
        return foo(ok=True, translated_header=translated_header, translation=translation)
    else:
        return foo(ok=False, message=error)    
    
    


class CSV_Excel_Reader():
    def __init__(self, **args):             # mandatory argument: config_path
        for k in args.keys():
                self.__setattr__(k, args[k])

    def __numtype(self, t_string):
        '''
        Function tries to convert into numtype (integer or float) or returns string unchanged
        
        @param t_string input string
        @return inter, float or string
        '''
        try:
            return int(t_string)
        except:
            try:
                return float(t_string.replace(',', '.'))
            except:
                return t_string


    def __read_csv(self, t_filename, thesaurus=None, desa4_compatibility=False, mandatory = [ ]):
        '''
            Function 
        
            @param t_filename name of file to be read (string)        
            @thesaurus   : Instance of type AuxThesaurus for translation of header
            @desa4_compatibility: not implemented yet
        
            returns "foo"-object:
                .ok      : True/False which indicates success
                .message : if ok=False, read message
                .data    : list of dictionaries, entry['header_col_1']= xx, entry['header_col_2']= yy etc.
        '''
        try:
            fh=open(t_filename)
        except:
            return foo(ok=False, message='file {0} not accessible'.format(t_filename))
        
        # parse header
        
        header_raw=[e.strip() for e in fh.readline().split(';')]
        res=parseHeader(header_raw, thesaurus)
        
        if res.ok==False:
            fh.close()
            return foo(ok=False, message='unknown column name\n'+res.message)
            
        #
        # class for checking if mandatory properties are available
        checker = checkMandatory( mandatory )            
            
                    
        header=res.translated_header
        
        lines=fh.readlines()
        fh.close
        
        data=[]
        for line in lines:
            entries=line.strip().split(';')
            row={}
            for index, e in enumerate(entries):
                if len(e)>0:
                    try:
                        row[header[index]]=self.__numtype(e)
                    except:
                        pass
            if checker.test(row) == True:
                data.append(row)
        return foo(ok=True, data=data, header=header)
        
    def readCSV(self, t_filename, t_data_type):
        if t_data_type == 'crd':
            thesaurus = AuxThesaurus(self.config_path / 'thesaurusCreepRupture.txt')
            dataTypeDefinition_crd = getTableDefinition(self.config_path / 'creepRuptureDef.txt')
            try:
                mandatory = dataTypeDefinition_crd.mandatory
            except:
                mandatory = [ ]
            
        if t_data_type == 'tensile':
            thesaurus=AuxThesaurus(self.config_path / 'thesaurusTensile.txt')
            dataTypeDefinition_tensile = getTableDefinition(self.config_path / 'tensileDef.txt')
            try:
                mandatory = dataTypeDefinition_tensile.mandatory
            except:
                mandatory = [ ]            
            
            
        parsing_result = self.__read_csv(t_filename, thesaurus = thesaurus.getKey, mandatory = mandatory)
        if parsing_result.ok == False:
            return parsing_result
            
        flag_for_dataset = {'crd':'creep_rupture', 'tensile':'tensile', 'creep':'creep'}        
        return foo(ok=True, data = [ foo(data=parsing_result.data, 
                                         data_type = flag_for_dataset[t_data_type] ) ] )
    
        
        
    
    
    def __getListOfDictionaries__(self, t_data_frame, t_thesaurus_function,  t_mandatory = []):
        
    #
    # transfer data from pandas data frame, translate or drop columns
    # return list of dictionary
        
        
        column_names_raw = t_data_frame.columns.values.tolist()

        
    #
    # translate column_names into standardized name where possible, or discard column
    #
        
        for col_name in column_names_raw:
            translated_col_name = t_thesaurus_function(col_name)
            if translated_col_name == None:
                t_data_frame = t_data_frame.drop(columns=[col_name])
            else:
                t_data_frame = t_data_frame.rename(columns = {col_name : translated_col_name})
                
        
        #
        # class for checking if mandatory properties are available
        checker = checkMandatory(t_mandatory)

        list_of_dictionaries=[]
        for index, raw_data_row in t_data_frame.iterrows():
            destination_row = {}
            for key, val in raw_data_row.items():
                try:
                    skip = isnan(val)
                except:
                    skip = False
                if skip==False and val != '':
                    destination_row[key]=val
                
            if checker.test(destination_row) == True:
                list_of_dictionaries.append(dict(destination_row))
        
        return list_of_dictionaries
            
    
    
    def readXLSX(self, t_filename):
        '''
            @param t_filename name of file to be read (string)
            
            read tries to detect data type creep_rupture or tensile or both
            
            returns "foo"-object:
                .ok      : True/False which indicates success
                .message : if ok=False, read message
                .data    : list of dictionaries, entry['header_col_1']= xx, entry['header_col_2']= yy etc.
        '''
        
        import pandas as PD
        
        try:
            XL = PD.ExcelFile(t_filename)
        except:
            return foo(ok=False, message='file {0} not accessible'.format(t_filename))
            
        existing_sheets = XL.sheet_names

        if len(existing_sheets) == 0: # no data available at all ... no price for you
            return foo(ok=False, message='file {0} does not contain data'.format(t_filename))

        if len(existing_sheets) == 1:
            
        # if the excel file contains only one sheet, it is assumed that this specific
        # sheet contains creep rupture data
            
            sheet_crd = existing_sheets[0]
            sheet_tensile = None
            
        else:
            
        # the reader tries to find the sheet for creep rupture
        
            lc_existing_sheets = [sheet_name.lower().replace(' ', '') for sheet_name in existing_sheets]        
        
        #
        # valid sheet names for creep rupture data are sheet1, tabelle1, creep_rupture
        # valid sheet name for tensile data are: tensile or wzv
        #
        # additionally the interfaces tries to read the tabsheet "best_tested_casts"
        #
        # upper/lower case and inner and outer white space is ignored 
        #
        
            sheet_crd = None
            for test_sheet_name in ['sheet1', 'tabelle1', 'creep_rupture']:
                try:
                    index = lc_existing_sheets.index(test_sheet_name)
                    sheet_crd = existing_sheets[index]
                    break
                except:
                    pass

            sheet_tensile = None
            for test_sheet_name in ['tensile', 'wzv', 'tensile_casts']:
                try:
                    index = lc_existing_sheets.index(test_sheet_name)
                    sheet_tensile = existing_sheets[index]
                    break
                except:
                    pass
                    
            sheet_best_tested_casts = None
            for test_sheet_name in ['best_tested_casts', 'best_tested_cast', 'best_tested']:
                try:
                    index = lc_existing_sheets.index(test_sheet_name)
                    sheet_best_tested_casts = existing_sheets[index]
                    break
                except:
                    pass            
            

        if sheet_crd == None:
            return foo(ok=False, message='no sheet with creep rupture data found in file {0}'.format(t_filename))
        
    #
    # try to read data from sheet_crd
    #
        
        crd_data_raw = XL.parse(sheet_name = sheet_crd)
        entry_a1 = crd_data_raw.columns.values.tolist()[0]
        if entry_a1.replace(' ', '').lower() == 'inputfiledesa42':
            crd_data_raw = XL.parse(sheet_name = sheet_crd, skiprows = 4)
        else:
            pass
        
        thesaurus = AuxThesaurus(self.config_path / 'thesaurusCreepRupture.txt')
        dataTypeDefinition_crd = getTableDefinition(self.config_path / 'creepRuptureDef.txt')
        try:
            mandatory_crd = dataTypeDefinition_crd.mandatory
        except:
            mandatory_crd = [ ]
                
        creep_rupture_data = self.__getListOfDictionaries__(crd_data_raw, thesaurus.getKey, mandatory_crd)
        
        retrieved_data_sets = [ foo ( data = creep_rupture_data, data_type = 'creep_rupture' ) ]
        
        
    #
    # repeat for tensile data if sheet_tensile exists
    #
    
        if sheet_tensile != None:
            tensile_data_raw = XL.parse(sheet_name = sheet_tensile)
            entry_a1 = tensile_data_raw.columns.values.tolist()[0]
            if entry_a1.replace(' ', '').lower() == 'inputfiledesa42':
                tensile_data_raw = XL.parse(sheet_name = sheet_tensile, skiprows = 4)
            else:
                pass            
            
            thesaurus = AuxThesaurus(self.config_path / 'thesaurusTensile.txt')
            dataTypeDefinition_tensile = getTableDefinition(self.config_path / 'tensileDef.txt')
            try:
                mandatory_tensile = dataTypeDefinition_tensile.mandatory
            except:
                mandatory_tensile = [ ]            
            
            tensile_data = self.__getListOfDictionaries__(tensile_data_raw, thesaurus.getKey, mandatory_tensile)
            retrieved_data_sets.append( foo ( data = tensile_data, data_type = 'tensile' ) )
        
    #
    # repeat for sheet with list of best tested casts:
    #
        if sheet_best_tested_casts != None:
            best_tested_raw = XL.parse(sheet_name = sheet_best_tested_casts, 
                                       skiprows = lambda x: x in [0, 1, 2, 3, 5, 6, 7, 8] )

            btc_data = []
            for index, raw_data_row in best_tested_raw.iterrows():
                for key, val in raw_data_row.items():
                    if val != '' and val != None:
#                        btc_data.append({ key.lower() : val } )
                        btc_data.append({ 'keyword' : key.lower(), 'value' : val } )
            retrieved_data_sets.append( foo ( data = btc_data, data_type = 'arbitrary' ) )
            
        
        return foo( ok=True, data = retrieved_data_sets )
        
        

    
    def readData(self, t_filename, t_data_type):
        '''
        Public method readData
            @param t_filename (string): name of file to be read
            @param t_data_type (string): tensile, creep or creep_rupture
        '''
        
        # test file type by extension and pass request to different routes
        #
    
        _, _, extension = separatePathFileExtension(t_filename)
    
        if extension == 'csv':
            return self.readCSV(t_filename, t_data_type)
        elif extension == 'xlsx':
            return self.readXLSX(t_filename)
        else:
            return foo(ok=False, message='file type {0} not recognized'.format(extension))


        
    def readLambdaCSV(self, t_filename):
        try:
            fh=open(t_filename)
        except:
            return foo(ok=False, message='file {0} not accessible'.format(t_filename))
        lines=fh.readlines()
        fh.close()
        
        data=[]
        for line in lines:
            row={}
            for entry in line.strip().split(';'):
                try:
                    key, val = entry.split('=')
                    row[key.strip()] = val.strip() 
                except:
                    pass
            data.append(row)
        return foo(ok=True, data=data)
            
        

#
# Pre-Processor perfoms auxiliary operations on raw data from input file
# - extract list of heats plus assign a unique id (integer)

#
# when appending data to existing file:
# - retrieve existing heatlist and consider for merger
# - retrieve existing creep-rupture data set and consider for merger
#


class DataPreprocessor():
    def __init__(self, **args):
        for k in args.keys():
            self.__setattr__(k, args[k])
    
    def getHeatList(self, t_dataset):
        heatlist=orderedlist()              # heat list MUST contain unique entries
        for subset in t_dataset.data:
            for d in subset.data:
                try:
                    heatlist.add(d['heat'])
                except:
                    pass
        self.heatList=foo(data_type='heat', data=[])
        for index, heat in enumerate(heatlist):
            row={'material_index':index+1,  'mat_id1':heat}
            self.heatList.data.append(row)
        return self.heatList
        
    def getMaterialIndex(self, heat):
        for entry in self.heatList.data:
            if entry['mat_id1']==heat:
                return entry['material_index']
        return -1
        
    def getSpecimenIndex(self, specimen):
        for entry in self.specimenList.data:
            if entry['specimen']==specimen:
                return entry['specimen_index']
        return -1        
        
    def getSpecimenList(self, t_dataset):
        res=foo(data_type='specimen', data=[]) # list of specimens might contain non-unique entries
        index=0
        for subset in t_dataset.data:
            for d in subset.data:
                try:
                    specimen = str(d['specimen']).strip()
                    if specimen !='':
                        index += 1                    
                        d['specimen_index']=index                        
                        specdata={'specimen':specimen, 'specimen_index':index, 'experiment_type':subset.data_type}
                        try:
                            specdata['material_index']=self.getMaterialIndex(d['heat'])
                        except:
                            pass
                        res.data.append(specdata)
                except:
                    pass
        self.specimenList = res
        return res
        
    def setMaterialIndex(self, t_dataset):
        for subset in t_dataset.data:
            for d in subset.data:
                try:
                    d['material_index']=self.getMaterialIndex(str(d['heat']))
                except:
                    pass                    
        
                
    def _set_SSRT_flag(self, t_data_set):
        for d in t_data_set.data:
            try:
                dedt = d['dedt_1']
                if dedt <= 0.1:
                    d['ssrt'] = True
                else:
                    d['ssrt'] = False
            except:
                d['ssrt'] = False
        return t_data_set
        
    def _set_is_broken_flag(self, t_data_set):
        for d in t_data_set.data:
            try:
                d['creep_rupture_time']
                d['specimen_is_broken'] = True
            except:
                d['specimen_is_broken'] = False
        return t_data_set        
        
    def setFlags(self, t_data_set):
        for subset in t_data_set.data:
            if subset.data_type == 'tensile':
                subset = self._set_SSRT_flag(subset)
            if subset.data_type == 'creep_rupture':
                subset = self._set_is_broken_flag(subset)
        return t_data_set
 
