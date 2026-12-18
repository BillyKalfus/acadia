import logging
from typing import Union, Callable, Literal, Any, List, Dict
from operator import or_
from functools import wraps, reduce
from dataclasses import dataclass
from binascii import hexlify,unhexlify
import json

import numpy as np

from .waveforms import WaveformMemory
from .symbolics import Operation, Symbol, ManagedResource
from .sequencer import Sequencer, Source, Destination, STP, DSPConfiguration, SequencerDatapathPort, is_numeric
from .firmware import Firmware
from acadia.rfdc import Channel

__all__ = ["Synchronizer", "DMASynchronizer", "RFDCSynchronizer", "Compiler"]

logger = logging.getLogger("acadia")

class Synchronizer:
    """
    A class for orchestrating instructions across processors and implementing 
    synchronization routines. Specific routines are carried out by dedicated 
    subclasses for enforcing different types of synchronization, and an error 
    will be thrown if an instruction is placed into a synchronization block 
    with which it is not compatible.
    
    Instances of :class:`Synchronizer` are context managers and the statements
    within them define the operations to be synchronized in some way. 
    """

    _active_instance = None

    @classmethod
    def add(cls, obj):
        logger.debug(f"Synchronized event added function {obj['function']}"
                     f"; notifying synchronizer with arguments: {obj}")     

        if cls._active_instance is None:
            raise ValueError("Attempted call to a synchronized function"
                             " outside of a synchronization context.")   
                    
        cls._active_instance._calls.append(obj)
              
    def __enter__(self):
        cls = self.__class__
        if cls._active_instance is not None:
            raise ValueError(f"Attempted to enter synchronizer with other synchronizer already active.")
        cls._active_instance = self
        logger.debug(f"Entered synchronizer")
        self._calls = []
        return self
                
    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_val is not None:
            return False

        logger.debug(f"Exited synchronizer")
        type(self)._active_instance = None
        return True

class DMASynchronizer(Synchronizer):
    """
    Aligns schedules of operations across DMAs. Aggregating calls inside of a DMASynchronizer will
    automatically manage triggering, insert delays for alignment, and determine blocking conditions.
    """
    
    ARBITRARY_CONTINUED = 0
    ARBITRARY = 1
    CONSTANT_CONTINUED = 2
    DWELL = 3
    BARRIER = 4
    DIRECT = 5
    
    def __init__(self, trigger=True, block=True):
        """
        :param trigger: If `True`, the DMAs that have been affected by any of the Synchronizer's calls
            will be triggered when the Synchronizer exits.
        :param block: If `True`, a loop will be inserted at the end of the Synchronizer that halts 
            sequencer execution until all DMAs affected by Synchronizer calls have completed running.
            Be careful that all DMAs being blocked on have been triggered!
        """
        self._dma_trigger = trigger
        self._dma_block = block

    @staticmethod
    def create_schedules(calls) -> List[Dict[Channel,List[Dict[str,Any]]]]:
        """
        Converts a sequence of function calls into individual
        subschedules separated by barriers. The complete schedule is a list, and
        each element of this list is a dict representing a single subschedule.
        The dict's keys are channels, and the values are lists containing
        all the commands issued on the channel during the subschedule.
        These commands are themselves dicts containing necessary arguments
        for commanding the DMA.
        """
        schedules = [{}]

        # A direct write to the DMA command FIFO prevents us from scheduling anything after it,
        # so let's keep track of whether we found one
        has_direct = False 

        for idx_call,call in enumerate(calls):
            function,acadia,args,kwargs,retval = call.values()

            # For DMA command calls, aggregate the details of the call and organize them by channel
            if function in [DMASynchronizer.ARBITRARY, DMASynchronizer.ARBITRARY_CONTINUED, DMASynchronizer.CONSTANT_CONTINUED, DMASynchronizer.DWELL]:
                
                if "length" not in kwargs:
                    raise KeyError(f"Unable to locate length in kwargs {kwargs}")

                # Extract and validate the channel
                if "channel" not in kwargs:
                    raise KeyError(f"Unable to locate channel in kwargs {kwargs}")
                
                channel = kwargs["channel"]

                if not isinstance(channel, Channel):
                    raise TypeError(f"Channel must be of type `Channel` (received"
                                    f" {channel}).")

                # Note that the values of the function constants are chosen
                # to match the command values for command_dma, so we can pass it 
                # right into the eventual function call arguments
                command_dict = {
                    "length": kwargs["length"],
                    "command_type": function,
                    "length_is_minus_one": kwargs.get("length_is_minus_one", False)
                }
                if function == DMASynchronizer.ARBITRARY:
                    if "address" not in kwargs:
                        raise KeyError(f"Unable to locate address in kwargs for arbitrary DMA command: {kwargs}")

                    command_dict["address"] = kwargs["address"]
                    
                schedule_dict = schedules[-1]
                if channel in schedule_dict:
                    schedule_dict[channel].append(command_dict)
                else:
                    schedule_dict[channel] = [command_dict]
                
            elif function == DMASynchronizer.BARRIER:
                # We can't put a barrier after a direct command
                if has_direct:
                    raise ValueError(f"Can't place barrier after a DMA direct command")

                # Start a new subschedule, new commands are automatically
                # added to the last one in the list
                schedules.append({})

            elif function == DMASynchronizer.DIRECT:
                if "channel" not in kwargs:
                    raise KeyError(f"Unable to locate channel in kwargs {kwargs}")

                has_direct = True
                command_dict = {
                    "command_type": function,
                    "command": kwargs["command"]
                }

                schedule_dict = schedules[-1]
                if kwargs["channel"] in schedule_dict:
                    schedule_dict[kwargs["channel"]].append(command_dict)
                else:
                    schedule_dict[kwargs["channel"]] = [command_dict]

            else:
                raise ValueError(f"Synchronizer called with unrecognized"
                                 f" function code: {function}")

        return schedules

    @staticmethod
    def calculate_subschedule_dwells(schedule, indeterminate_types: List, last: bool = False) -> tuple[Dict[Channel,List[Dict[str,Any]]], Operation, Dict]:
        """
        Given a list of subschedules within a single synchronizer, the 
        barriers are reconciled by inserting dwells on channels prior to each 
        barrier so that all channels are aligned in their command execution 
        at the point of the barrier. The total length of the subschedule is 
        calculated by first finding the longest total sequence on any channel in the 
        subschedule, and defining its endpoint to be the total length of the 
        subschedule. Then, dwells are inserted on any other channels 
        that are used after the barrier, so that the total length of all their 
        commands in the current subschedule matches the longest one. This means that 
        at the point when the longest sequence completes, the sequences for all other 
        channels are completing as well, thus guaranteeing that all channels begin the 
        following subschedule at the same time (the time of the barrier).

        For example, let's assume that in a given subschedule, channel n has a sequence 
        of commands with total length l_n and another channel m has a sequence of total 
        length l_m. If l_m > l_n, then a dwell will be inserted on channel n of length 
        l_m - l_n so that both channels are completing their subschedules at a time 
        l_m after they started. If this subschedule is followed by another one with commands
        on a third channel p, then a dwell will be inserted in the current subschedule
        on channel p of length l_m, so that it also begins its subschedule at the same time
        as channels m and n.

        Because some commands may be of indeterminate length, determining the length
        of a subschedule (and therefore, deciding dwells to precede future commands) 
        is not always possible (or can lead to unacceptable overhead to compute 
        them at runtime). Therefore, when a command in a subschedule has an indeterminate 
        length, the following strategy is used:

        - All other channels that require a dwell compensating for the length of the 
        indeterminate command will receive a dwell of *matching* length. 
        
        - The channel with the most indeterminate commands is assumed to be the 
        longest sequence, regardless of the lengths of any other channel, 
        determinate or not.

        - Dwells are calculated for determinate and indeterminate commands separately. 
        
        The following examples demonstrate this strategy:
        
        - Suppose that channel m has a determinate command of length 5 and an 
        indeterminate command of length l_m, and a channel n has a determinate 
        command of length 3 and an indeterminate command of length l_n. If it 
        cannot be known at compile time whether l_m = l_n, an error is raised. 
        The actual value need not be known, they just must be known to be equal. 
        If they are equal, then channel n will receive a dwell of length 5-3 = 2 
        to compensate for the difference in determinate command lengths. The total
        length of both subschedules is then l_m + 5.

        - Suppose that channel m has a determinate command of length 5 and an 
        indeterminate command of length l_m, and a channel n has a determinate 
        command of length 3 and two indeterminate commands of length l_n1 and l_n2.
        If it cannot be known at compile time whether l_m is equal to l_n1 or l_n2, 
        an error is raised. Suppose without loss of generality that l_m = l_n1. 
        Then, channel m will receive a dwell of length l_n2 so that the total
        length of indeterminate commands on both channels is l_n1 + l_n2. Channel n 
        will also receive a dwell of length 5-3 = 2 to compensate for the 
        difference in determinate commands. The total length of both subschedules 
        is then l_n1 + l_n2 + 5.

        Equality between indeterminate command lengths can only be established 
        when the two lengths are Source objects referring to the same Register 
        or DSP (but they need not be the same object). Otherwise, they are 
        assumed to be unequal.

        Only Registers and DSPs are valid for use as indeterminate command sources.
        Any other source will throw an error.

        Lengths given by Symbols and Operations are assumed to be determinate, 
        since the values of Symbols and Operations are required to be 
        resolveable by assembly time. Length calculations are kept symbolic throughout
        compilation, so Symbols and Operations that are unassigned or unresolveable 
        at compile time are still assumed to be determinate and will be computed at 
        assembly time.
        """

        # Let's first validate the subschedules and make sure that 
        # everything is valid and that they contain all the necessary information
        
        if not isinstance(schedule, dict):
            raise TypeError(f"Received schedule of invalid type: {type(schedule)}")

        logger.debug(f"Schedule contains {len(schedule)} channels")

        # Keep track of all the indeterminate commands scheduled on each channel, so that
        # we can make sure that they're all resolveable
        # While we're iterating, we'll also gather the lengths of all the determinate commands
        # so that we can compute dwells for these later
        indeterminate_commands = {c: [] for c in schedule.keys()}
        determinate_lengths = {c: 0 for c in schedule.keys()}
        for channel,channel_schedule in schedule.items():
            if not isinstance(channel, Channel):
                raise TypeError(f"Received channel of invalid type: {type(channel)}")

            if not isinstance(channel_schedule, list):
                raise TypeError(f"Received channel schedule of invalid type: {type(channel_schedule)}")

            logger.debug(f"Processing commands in subschedule for channel"
                         f" {str(channel)} ({len(channel_schedule)} commands)")

            for command in channel_schedule:
                if not isinstance(command, dict):
                    raise TypeError(f"Found command of invalid type: {type(command)}")  

                # We know that if we receive a direct command, there can't be a barrier after it
                # this means that we must be in the last subschedule. However, we shouldn't call
                # calculate_subschedule_dwells for the last subschedule
                if command["command_type"] == DMASynchronizer.DIRECT:
                    raise ValueError(f"Found a DIRECT command in a subschedule passed to"
                                     f" calculate_subschedule_dwells: {command}")
                
                if "length" not in command:
                    raise KeyError(f"Command missing length")

                if "command_type" not in command:
                    raise KeyError(f"Command missing command type")

                if command["command_type"] == DMASynchronizer.ARBITRARY and "address" not in command:
                    raise KeyError(f"Arbitrary command missing address")

                length = command["length"]
                if isinstance(length, tuple(indeterminate_types)):
                    # Either a register or a DSP
                    logger.debug(f"Found indeterminate command from source {str(length)}")
                    indeterminate_commands[channel].append(command)
                    
                elif np.issubdtype(type(length), int) or isinstance(length, (np.uint32, np.int32)) or isinstance(length, (Symbol, Operation)):
                    if command["length_is_minus_one"]:
                        determinate_lengths[channel] += length + 1
                    else:
                        determinate_lengths[channel] += length
                else:
                    raise TypeError(f"Received command length of invalid type: {type(length)}")

        logger.debug(f"Command types validated."
                    f" Indeterminate-length command counts:"
                    f" {', '.join([f'{c}: {len(l)}' for c,l in indeterminate_commands.items()])}")

        # All the types have been validated. If this isn't the last schedule in the synchronizer,
        # we need to make sure that the conditions are met for us to insert the appropriate dwells
        # for the next one
        if last:
            logger.debug(f"No dwells needed for last subschedule in synchronizer")
            return {}

        # In preparation for the upcoming barrier, we need to make sure that we can insert 
        # dwells of appropriate length on all the channels with indeterminate commands
        # We'll sort the grouping of channels with indeterminate commands by the number of indeterminate
        # commands they have (in reverse order, so that the channel with the most indeterminate commands is first)
        indeterminate_commands_channels_sorted = sorted(indeterminate_commands.keys(), key=lambda l: len(indeterminate_commands[l]), reverse=True)
        
        # We need to make sure that the sets of indeterminate commands on every other channel 
        # are each a subset of those on the channel with the most
        longest_indeterminate_sequence = indeterminate_commands[indeterminate_commands_channels_sorted[0]]
        logger.debug(f"Longest indeterminate sequence (on channel {indeterminate_commands_channels_sorted[0]}) has {len(longest_indeterminate_sequence)} command(s)")

        for channel in indeterminate_commands_channels_sorted:
            for command in indeterminate_commands[channel]:
                if command not in longest_indeterminate_sequence:
                    raise ValueError(f"Command on channel {channel}"
                                    f" not found in longest sequence.")

        logger.debug(f"Indeterminate subsets validated.")

        # Use the lists generated above to determine the dwells we should add to each 
        # channel to compensate for the other channels' indeterminate commands
        logger.debug(f"Reconciling indeterminate dwells")
        dwell_commands = {c: [] for c in schedule.keys()}
        for channel,channel_schedule in schedule.items():
            for command in longest_indeterminate_sequence:
                if command not in channel_schedule:
                    cmd = {k:v for k,v in command.items() if k != "command_type"}
                    cmd["command_type"] = DMASynchronizer.DWELL
                    dwell_commands[channel].append(cmd)
        logger.debug("Reconciled.")

        # Add the determinate dwells
        # We need dedicated logic to check if the lengths list has only one element because if we pass only one
        # argument to max(), it will try to iterate over it, and if we pass the argument to max() as a list with
        # only one element, the compiler won't detect the list argument as numeric and will fail to compile it
        # Fortunately, this is also a good opportunity to avoid creating NOPs, because when there's only one command
        # of determinate length, we can avoid inserting a nulled command on the channel that it pushes to
        if len(determinate_lengths) == 1:
            longest_determinate_sequence_length = list(determinate_lengths.values())[0]
            longest_determinate_sequence_channel = list(determinate_lengths.keys())[0]
            logger.debug(f"Only one determinate-length command found in subschedule"
                        f" (on channel {str(longest_determinate_sequence_channel)},"
                        f" length {longest_determinate_sequence_length}),"
                        f" creating dwell of identical length for other channels in subschedule")
            for channel in schedule.keys():
                if channel != longest_determinate_sequence_channel:
                    dwell_commands[channel].append({
                        "command_type": DMASynchronizer.DWELL,
                        "length": longest_determinate_sequence_length,
                        "length_is_minus_one": False
                    })
        else:
            longest_determinate_sequence_length = Operation(builtins.max, *list(determinate_lengths.values()))
            logger.debug(f"Determinate dwells validated."
                        f" Channels with determinate-length commands:"
                        f" {', '.join([f'{c}: {l}' for c,l in determinate_lengths.items()])}")
            
            for channel,channel_schedule in schedule.items():
                dwell_commands[channel].append({
                    "command_type": DMASynchronizer.DWELL,
                    "length": longest_determinate_sequence_length - determinate_lengths[channel],
                    "length_is_minus_one": False
                })

        return dwell_commands, longest_determinate_sequence_length, longest_indeterminate_sequence


    @staticmethod
    def merge_schedules(schedules: List, indeterminate_types: List) -> Dict[Channel,List[Dict[str,Any]]]:
        """
        Combine schedules, adding padding as necessary to align channel 
        schedules are barrier boundaries. Note that the elements of 
        the provided argument will be modified, extending the individual
        schedules with dwells as necessary.

        The return value is a single combined schedule for all channels
        involved in any provided schedules.
        """
        # Determine the dwells associated with each sub-schedule 
        # except for the last one, since no dwell is needed for that.
        # We can also safely call calculate_subschedule_dwells on every 
        # subschedule we iterate over, since direct commands can only be in the last one
        logger.debug(f"Merging {len(schedules)} subschedules")
        for idx_schedule in range(len(schedules)-1):
            logger.debug(f"Calculating dwells for subschedule {idx_schedule}")
            dwell_commands, longest_determinate_sequence_length, longest_indeterminate_sequence = DMASynchronizer.calculate_subschedule_dwells(schedules[idx_schedule], indeterminate_types)
            
            # Add dwells to channels that need them
            logger.debug(f"Subschedule {idx_schedule} has {len(dwell_commands)} channels with added alignment dwells")
            for channel,channel_dwells in dwell_commands.items():
                logger.debug(f"{str(channel)}: {len(channel_dwells)} dwells")
                schedules[idx_schedule][channel].extend(channel_dwells)

            # Take the list of dwells created for this subschedule and
            # add dwells for channels used in future subschedules that 
            # didn't have anything scheduled here
            logger.debug(f"Adding dwells to channels in future subschedules")
            for idx_next_schedule in range(idx_schedule+1, len(schedules)):
                logger.debug(f"Examining future subschedule {idx_next_schedule}")
                for channel in schedules[idx_next_schedule].keys():
                    if channel in schedules[idx_schedule]:
                        logging.debug(f"Channel {str(channel)} already in current schedule, no compensating dwells added")
                    else:
                        # We found a channel in a future subschedule that doesn't have 
                        # anything in the current subschedule, so we need to add enough dwells
                        # to compensate for this full subschedule
                        logging.debug(f"Channel {str(channel)} found in future subschedule {idx_next_schedule}"
                                      f" with no commands in the current subschedule ({idx_schedule})")
                        new_schedule = []
                        for cmd in longest_indeterminate_sequence:
                            new_cmd = {k:v for k,v in cmd.items() if k != "command_type"}
                            new_cmd["command_type"] = DMASynchronizer.DWELL
                            new_schedule.append(new_cmd)

                        logging.debug(f"Added {len(new_schedule)} indeterminate dwells to {str(channel)}")
                        
                        # Finally, add the determinate part of the current subschedule
                        new_schedule.append({
                            "command_type": DMASynchronizer.DWELL,
                            "length": longest_determinate_sequence_length, 
                            "length_is_minus_one": False
                        })

                        # Since this channel has no entry in the master list, 
                        # we can just assign it here
                        schedules[idx_schedule][channel] = new_schedule
        
        # We've now properly aligned every subschedule and added dwells to them, so we can combine them all
        logger.debug(f"Combining all compensated subschedules")
        combined_schedules = {}
        for idx_schedule,schedule in enumerate(schedules):
            logger.debug(f"Adding commands for subschedule {idx_schedule}")
            for channel, channel_schedule in schedule.items():
                logger.debug(f"Adding {len(channel_schedule)} commands for channel {str(channel)}")
                if channel not in combined_schedules:
                    combined_schedules[channel] = []
                combined_schedules[channel].extend(channel_schedule)

        return combined_schedules

    @staticmethod
    def calculate_trigger_delay(
        combined_schedules,
        is_dma_bus_port_pipelined: List[bool],
        is_dma_trigger_dataport_bus_port_pipelined: bool,
        dma_trigger_dataport_output_pipeline_cycles: List[bool],
        dma_fifo_latencies: Dict[str,int]
    ) -> int:
        """
        There's a small latency before the descriptor appears at the DMA FIFO output after pushing to it.
        Because of this, we can't trigger immediately after pushing to the DMA FIFO. if there
        are enough other instructions between when we push the first command to all channels and when we 
        trigger, this could make up for it, but if there aren't, we need to delay manually 
        
        First note that the DMA receives the trigger synchronously, so when 
        trigger goes high, the DMA loads the FIFO output at the next cycle. This means
        that at the latest, the FIFO must update its output with the newly-pushed
        data at the same edge that trigger is raised high.
         
        We first need to know how long data takes to propagate through the FIFO.
        Let's define a latency of zero to mean that the FIFO is combinational; if we
        push to the FIFO, it immediately appears at the output, and in principle one 
        could raise trigger in the same cycle. A latency of 1 means that we could
        trigger in the next cycle immediately after pushing. Because of the architecture
        of the sequencer's bus, we can't trigger in the same cycle as we push to the FIFO, 
        so if the FIFO has a latency of 1, we don't need to insert any delays.
        
        Simulation tells us the FIFO latency, and this is stored in the firmware configuration.
        Now, the bus also doesn't necessarily have the same propagation delay from the sequencer to the DMA
        as it does to the trigger dataport. These values are stored in the firmware configuration, so we 
        can start by figuring out which channel in the complete schedule has the longest propagation to its
        DMA register interface, since this sets the limit on how long we need to wait 
        """
        push_propagations = {}
        for channel in combined_schedules.keys():
            push_propagations[channel] = 1 if is_dma_bus_port_pipelined[channel.num() + (0 if channel.is_dac else 16)] else 0

        # Then we can find the same quantities for the trigger
        trigger_propagations = {}
        for channel in combined_schedules.keys():
            trigger_propagations[channel] = dma_trigger_dataport_output_pipeline_cycles[channel.num() + (0 if channel.is_dac else 16)]
            if is_dma_trigger_dataport_bus_port_pipelined:
                trigger_propagations[channel] += 1

        # Now we can find the required number of cycles between when the first push happens and when the trigger is applied
        # based on when they actually reach the DMAs
        required_delays = {}
        for channel in combined_schedules.keys():
            # If the sequencer could trigger in the same cycle as pushing to the FIFO, how far apart would they arrive at the DMA?
            push_to_trigger_time = trigger_propagations[channel] - push_propagations[channel]
            
            # So, determine how many delay cycles that we would still need in order to ensure that the trigger arrives
            # a sufficient number of cycles after we push
            required_delays[channel] = dma_fifo_latencies[channel] - push_to_trigger_time
        
        # We only need as much latency as is necessary to appropriately separate 
        # the first FIFO push for a given channel and its corresponding trigger. 
        # However, if we write multiple times to a FIFO, this counts as cycles that
        # separate the first push from the trigger, so we don't need to add as many
        # NOPs
        # Therefore, we'll figure out how many pushes we have in the schedule after 
        # we've added the first push to each necessary channel.
        # DMA commands were added in an interleaved way, so all we need to do is figure out
        # how many commands are in the schedule across all channels after the first one from each
        num_pushes_after_last_first_push = sum([len(s)-1 for s in combined_schedules.values()])

        # Now we'll figure out how many cycles in total we need between the push and the trigger
        # TODO: if different DMAs have different amounts of required latency, we could
        # determine individually how much each channel needs. we'll ignore this for
        # now and just use the DMA that requires the longest delay, and verify that
        # we have at least that much. it will be typical that the propagation for both 
        # the DMA registers and the trigger dataport will be the same for all the DMAs 
        # anyway
        required_delay = max(required_delays.values())
        
        return max(0, required_delay - num_pushes_after_last_first_push)

    
    def __exit__(self, exc_type, exc_val, exc_tb):      
        # Don't bother doing anything if an exception was raised 
        if exc_val is not None:
            return super().__exit__(exc_type, exc_val, exc_tb)

        self._acadia = None

        logger.debug(f"DMA synchronizer exited with {len(self._calls)} function calls, processing commands")

        if len(self._calls) == 0:
            raise ValueError("Empty synchronizer")
        
        # Extract an acadia object from one of the calls
        for idx_call,call in enumerate(self._calls):
            function,acadia,args,kwargs,retval = call.values()
            
            if self._acadia is None:
                self._acadia = acadia
            elif acadia is not self._acadia:
                raise ValueError(f"Unable to synchronize different instances"
                                 f" of `Acadia`")

        if self._acadia._active_sequencer is None:
            raise ValueError(f"Synchronizers may only be used on the sequencer.")

        # Create individual subschedules from the total list of calls
        logger.debug("Creating subschedules")
        schedules = DMASynchronizer.create_schedules(self._calls)

        logger.debug(f"Created {len(schedules)} subschedules")
        for idx_schedule, schedule in enumerate(schedules):
            count_str = ', '.join([f'{str(c)} ({len(l)} commands)' for c,l in schedule.items()])
            logger.debug(f"Subschedule {idx_schedule}"
                f" involves the following channels: {count_str}")

        if len(schedules) == 1 and len(schedules[0]) == 0:
            raise ValueError(f"Empty synchronizer")

        # Insert dwells and combine the schedules 
        combined_schedules = DMASynchronizer.merge_schedules(schedules, indeterminate_types=[self._acadia.sequencer().Register, self._acadia.sequencer().DSP])

        # Now actually command the DMA to trigger
        # For latency reasons discussed below, we'll interleave the channels that
        # we push to, to maximize the time in between when a channel gets its first
        # push and the eventual trigger
        longest_schedule_length = max([len(s) for s in combined_schedules.values()])
        for i in range(longest_schedule_length):
            for channel, channel_schedule in combined_schedules.items():
                if i < len(channel_schedule):
                    command = channel_schedule[i]

                    # Convert direct commands to arbitrary, 
                    # since the direct commands is only needed for scheduling and validation
                    if command["command_type"] == DMASynchronizer.DIRECT:
                        command["command_type"] = DMASynchronizer.ARBITRARY
                        
                    self._acadia.command_dma(channel=channel, **command)

        self._dma_mask = reduce(or_, [(1 << (c.num() + (0 if c.is_dac else 16))) for c in combined_schedules.keys()])

        if self._dma_trigger:
            nops = DMASynchronizer.calculate_trigger_delay(
                combined_schedules,
                is_dma_bus_port_pipelined=self._acadia._firmware["sequencer_bus"]["dma_pipeline"],
                is_dma_trigger_dataport_bus_port_pipelined=self._acadia._firmware["sequencer_bus"]["dma_trigger_dataport"]["bus_pipeline"],
                dma_trigger_dataport_output_pipeline_cycles=self._acadia._firmware["sequencer_bus"]["dma_trigger_dataport"]["pipeline"],
                dma_fifo_latencies={c: self._acadia._firmware["rfdc"]["dac" if c.is_dac else "adc"]["dma_fifo_latency"][c.num()] for c in combined_schedules.keys()}
            )

            for _ in range(nops):
                self._acadia.sequencer().nop(comment=f"Delay accounting for DMA FIFO latency")
            
            # The only parent object that we could have had was an Acadia object,
            # so we know on which object we should call dma_trigger
            dma_trigger_device = self._acadia._firmware.sequencer_bus_decoder["dma_trigger_dataport"]
            self._acadia.sequencer().bus_write(address=dma_trigger_device.address().value(),
                            data=self._dma_mask,
                            comment="Trigger DMAs")

        if self._dma_block:
            # Wait until all the DMAs in the mask have completed
            dma_running_device = self._acadia._firmware.sequencer_bus_decoder["dma_running_dataport"]
            bus_op = self._acadia.sequencer().bus_read(dma_running_device.address().value(),
                        latency=self._acadia._bus_latency("dma_running_dataport"))
            with self._acadia.sequencer().repeat_until(bus_op & self._dma_mask == 0):
                pass

        super().__exit__(exc_type, exc_val, exc_tb)

class RFDCSynchronizer(Synchronizer):
    """
    Synchronizes frequency and phase updates for NCOs, 
    DAC VOP and ADC DSA updates for the analog datapaths, and DAC TDD signals. 
    The constants below indicate how functions should be identified in order to
    carry out the correct behavior in the synchronizer. For synchronized 
    functions that don't have the channel to be acted on as a parent, the 
    first positional argument must be the channel (if the channel is not 
    expected to be passed in as a keyword argument; if so, the corresponding
    keyword value will be used).
    """

    NCO_FREQUENCY = 2
    NCO_PHASE = 3
    NCO_PHASE_RESET = 4
    VOP = 5
    DSA = 6
    TDD = 7
    
    def __init__(self, nco_pl_event=False):
        self._nco_pl_event = nco_pl_event
    
    def __exit__(self, exc_type, exc_val, exc_tb):        
        # Keep track of the aggregate values of all the calls
        nco_phase_reset = 0
        nco_update_enables = [0]*8
        nco_update_request = 0
        vop_dsa_update_reg = 0
            
        # The DAC VOP codes each have their own register but the DSA codes
        # are stored together by tile, so we need to aggregate
        tile_dsa_codes = [0]*4
        
        tdd_mode_set_reg = 0
        tdd_mode_clear_reg = 0
        
        self._acadia = None
        
        for call in self._calls:
            function,acadia,args,kwargs,retval = call.values()
            
            if self._acadia is None:
                self._acadia = acadia
            elif acadia is not self._acadia:
                raise ValueError(f"Unable to synchronize different instances of `Acadia`")

            if self._acadia._active_sequencer is None:
                raise ValueError(f"RFDC calls may only be synchronized on the sequencer.")

            channel = kwargs["channel"] if "channel" in kwargs else args[0]
            if not isinstance(channel, Channel):
                raise TypeError(f"Unable to identify channel (received {channel}).")
            
            
            rfdc_bit_position = 1 << (channel.num() if channel.is_dac else channel.num()+16)
                
            if function == RFDCSynchronizer.NCO_FREQUENCY:
                # The bit position for the channel in the update request and 
                # phase reset registers
                nco_update_request |= 1 << ((channel.tile+4) if not channel.is_dac else channel.tile)

                # Which register for setting the update enable pins does this 
                # channel belong to?
                update_enable_reg = 4*channel.tile + (4 if not channel.is_dac else 0)

                # if kwargs["low"]:
                nco_update_enables[update_enable_reg] |= (1 << 0) << (6*channel.block)
                # if kwargs["mid"]:
                nco_update_enables[update_enable_reg] |= (1 << 1) << (6*channel.block)
                # if kwargs["high"]:
                nco_update_enables[update_enable_reg] |= (1 << 2) << (6*channel.block)

            elif function == RFDCSynchronizer.NCO_PHASE:
                # The bit position for the channel in the update request and 
                # phase reset registers
                nco_update_request |= 1 << ((channel.tile+4) if not channel.is_dac else channel.tile)

                # Which register for setting the update enable pins does this 
                # channel belong to?
                update_enable_reg = 4*channel.tile + (4 if not channel.is_dac else 0)

                # if kwargs["low"]:
                nco_update_enables[update_enable_reg] |= (1 << 3) << (6*channel.block)
                # if kwargs["high"]:
                nco_update_enables[update_enable_reg] |= (1 << 4) << (6*channel.block)

            elif function == RFDCSynchronizer.NCO_PHASE_RESET:
                # The bit position for the channel in the update request and 
                # phase reset registers
                nco_update_request |= 1 << ((channel.tile+4) if not channel.is_dac else channel.tile)

                # Which register for setting the update enable pins does this 
                # channel belong to?
                update_enable_reg = 4*channel.tile + (4 if not channel.is_dac else 0)

                nco_phase_reset |= rfdc_bit_position
                nco_update_enables[update_enable_reg] |= (1 << 5) << (6*channel.block)
                
            elif function == RFDCSynchronizer.VOP:
                vop_dsa_update_reg |= 1 << (4*channel.tile + channel.block)
                
            elif function == RFDCSynchronizer.DSA:
                vop_dsa_update_reg |= 1 << (16 + channel.tile)
                data = args[0] << (channel.block*5)
                mask = 0b11111 << (channel.block*5)
                tile_dsa_codes[channel.tile] = (tile_dsa_codes[channel.tile] & ~mask) | data
                
            elif function == RFDCSynchronizer.TDD:
                if args[0]:
                    tdd_mode_set_reg |= rfdc_bit_position
                else:
                    tdd_mode_clear_reg |= rfdc_bit_position
        
        rts_address = self._acadia._firmware.rfdc_rts_regs.address().value()
        seq = self._acadia._active_sequencer

        # Generate register writes for all the NCO updates that need to happen
        if nco_update_request != 0:
            for tile in range(8):
                if nco_update_enables[tile] != 0:
                    seq.bus_write(address=rts_address + 0x60 + tile,
                                    data=nco_update_enables[tile], 
                                    comment=f"Set update enable for tile {tile}")

            if nco_phase_reset != 0:
                seq.bus_write(address=rts_address + 0x68, 
                                data=nco_phase_reset,
                                comment="Set phase reset register")

            # Carry out the procedure for a synchronized update with SYSREF
            # We'll assume that the SYSREF is already being generated continuously

            # 1. Set dac0_sysref_int_gating high and pulse dac0_nco_update_req
            seq.bus_write(address=rts_address + 0x69, 
                            data=((1 << 8) | (1 << 0)),
                            comment="Set sysref_gating high and dac0_nco_update_req")
            seq.nop()
            seq.bus_write(address=rts_address + 0x69, 
                            data=(1 << 8),
                            comment="Clear dac0_nco_update_req")

            # 2. Wait until dac0_nco_update_busy[1] goes high, indicating that
            #    SYSREF has been properly gated
            with seq.repeat_until(seq.bus_read(rts_address) & (1 << 1) != 0):
                pass

            # 3. Pulse the rest of the nco_update_req signals if necessary
            #    (and make sure to keep dac0_sysref_int_gating high)
            if (nco_update_request & ~(1 << 0)) != 0:
                seq.bus_write(address=rts_address + 0x69, 
                            data=((1 << 8) | nco_update_request),
                            comment="Set the other nco_update_req signals")
                seq.nop()
                seq.bus_write(address=rts_address + 0x69, 
                                data=(1 << 8),
                                comment="Clear the other nco_update_req signals")

            # 4. Wait until all the busy outputs (except for dac0_nco_update_busy[1])
            #    are low
            m = 0xFFFF & ~(1 << 1)
            with seq.repeat_until(seq.bus_read(rts_address) & m == 0):
                pass

            # 5. Re-enable SYSREF by pulsing dac0_sysref_int_reenable
            seq.bus_write(address=rts_address + 0x69, 
                            data=((1 << 9)|(1 << 8)),
                            comment="Set dac0_sysref_int_reenable")
            seq.nop()
            seq.bus_write(address=rts_address + 0x69, 
                            data=(1 << 8),
                            comment="Clear dac0_sysref_int_reenable")

            # 6. Wait until dac0_nco_update_busy[1] goes low
            with seq.repeat_until(seq.bus_read(rts_address) & 0xFFFF == 0):
                pass

            # Do we ever need to set dac0_nco_sysref_int_gating low? If so, do it here
            seq.bus_write(address=rts_address + 0x69, 
                            data=0,
                            comment="Clear sysref_gating")

            if self._nco_pl_event:
                # Write the PL event register
                # The bit pattern is the same as for the update request register
                # and the blocks we want to drive events for will be the same
                # Pulse it for one cycle
                seq.bus_write(address=rts_address + 0x6C, 
                                data=nco_update_request,
                                comment="Set the pl_event register")
                seq.nop()
                seq.bus_write(address=rts_address + 0x6C, 
                                data=0,
                                comment="Clear the pl_event register")

        # Write any DSA updates
        for i in range(4):
            if vop_dsa_update_reg & (1 << (16+i)):
                seq.bus_write(address=rts_address + 0x80, 
                                data=tile_dsa_codes[i],
                                comment=f"Set DSA register for tile {i}")

        # Update VOP if necessary
        if vop_dsa_update_reg != 0:
            seq.bus_write(address=rts_address + 0x6D, 
                            data=vop_dsa_update_reg,
                            comment=f"Set VOP/DSA update register")

        if tdd_mode_set_reg != 0:
            seq.bus_write(address=rts_address + 0x6B, 
                            data=tdd_mode_set_reg,
                            comment="Write TDD mode set register")
        if tdd_mode_clear_reg != 0:
            seq.bus_write(address=rts_address + 0x6C, 
                            data=tdd_mode_clear_reg,
                            comment="Write TDD mode clear register")
            
        super().__exit__(exc_type, exc_val, exc_tb)

@dataclass
class StreamConfiguration:
    """
    An abstraction for configurations of the stream processing path.
    """
    
    input_source: object
    module: str 
    input_resource: object
    module_resource: object
    adc_switch_master: int
    adc_switch_slave: int
    input_switch_master: int
    input_switch_slave: int
    
    def output_datamover(self):
        return f"module{self.input_switch_slave}_s2mm_datamover"

class Compiler:
    """
    This class contains many functions that one will use when writing
    programs for Acadia. They mostly translate high-level actions into 
    sequencer commands for interacting with the bus, etc.
    """

    CMACC_QUADRANT_1 = 0
    CMACC_QUADRANT_2 = 1 << 19
    CMACC_QUADRANT_3 = (1 << 19) | (1 << 20)
    CMACC_QUADRANT_4 = 1 << 20

    def __init__(self, firmware):
        self._firmware = firmware

        # Create a Processor object for the sequencer
        # Note that the Processors cannot be ManagedMemory (and therefore, have the
        # Processor objects keep track of their instruction memory usage) 
        # because when Instruction objects are requested, the number of native
        # instruction words that they'll compile into isn't know until ``compile``
        # is actually called, which only happens once all the Instruction
        # resources have been created
        self._sequencer_type = ManagedResource("Sequence", (Sequencer,), {})
                    
        # When we enter contexts, keep track of the active sequencer
        self._active_sequencer = None

        def input_switch_port(res_self):
            return self._firmware.stream_inputs()[res_self.kind][res_self._resource_id]
        
        self._stream_input_resources = {k: ManagedResource(f"{k}StreamInput", 
                                                            (), 
                                                            {"kind": k, 
                                                            "switch_port": input_switch_port}, 
                                                            allocation_limit=len(v)) 
                                        for k,v in self._firmware.stream_inputs().items()}
        
        def module_switch_port(res_self):
            return self._firmware.stream_modules()[res_self.kind][res_self._resource_id]
        
        self._stream_module_resources = {k: ManagedResource(f"{k}Module", 
                                                            (), 
                                                            {"kind": k,
                                                            "switch_port": module_switch_port}, 
                                                            allocation_limit=len(v)) 
                                        for k,v in self._firmware.stream_modules().items()}
        
        self._stream_configurations = []

    def requires_sequencer(func):
        """
        A decorator for functions that must be 
        called in a function being compiled as a sequence.

        :param func: Function to wrap
        :type func: callable
        """

        @wraps(func)
        def _wrapped(compiler_self, *args, **kwargs):
            if compiler_self._active_sequencer is None:
                raise TypeError(f"Function {func.__name__} must be"
                                " called in the context of a sequencer.")
            return func(compiler_self, *args, **kwargs)
            
        return _wrapped

    def sequencer(self) -> Sequencer:
        """
        Create and store a new sequencer object associated with this system,
        if a sequencer is not already active (in which case, that one is 
        returned).
        """

        if self._active_sequencer is not None:
            return self._active_sequencer
        
        return self._sequencer_type()
    
    def sequence(self, func: Callable) -> Any:
        """
        Compiles a Python function as a sequence for the Acadia sequencer. 
        The wrapped function should accept an instance of :class:`Acadia` as
        its sole argument.
        
        :param func: Function to be compiled as a Sequencer sequence.
        :type func: callable with one argument of type :class:`Sequencer`
        """

        # Get a new sequence resource
        s = self.sequencer()
        
        # Drive the sequencer done pin low
        s.bus_write(address=self._firmware.sequencer_bus_decoder["sequencer_done_dataport"].address(), data=0)
        
        # Store this particular Sequencer instance as an instance member of the 
        # Acadia object so that helper functions of the Acadia object know to 
        # use it
        self._active_sequencer = s
        
        # Call the function to populate the sequencer object and compile it
        with s:
            # Reset all the stream modules
            # self.reset_all_streams()

            # Clear the stream offsets
            # Technically this isn't needed because resetting the streams resets 
            # the Datamover controller which clears the address offset register, 
            # but compiling in these instructions makes it easy to update them
            # for module_num,module in enumerate(self._firmware["stream_processing_path"]["modules"]):
            #     datamover_name = f"module{module_num}_s2mm_datamover_controller"
            #     bus_address_base = self._firmware.sequencer_bus_decoder[datamover_name].address().value()
            #     self._active_sequencer.bus_write(address=bus_address_base+3, 
            #                                     data=0,
            #                                     comment=f"Clear offset for"
            #                                             f" {datamover_name}"
            #                                             f" ({module['kind']})")

            retval = func(self)
            
        self._active_sequencer = None

        # Add one instruction buffer between the end of the program and completion reporting,
        # just for sanity (TODO maybe this isn't needed anymore?)
        s.nop()

        # Report to the PS that the sequencer is halted
        s.bus_write(address=self._firmware.sequencer_bus_decoder["sequencer_done_dataport"].address(), data=1)

        s.halt()
        
        # Because the sequence resource object was created before we knew its 
        # size and because we know that the size won't change from this point,
        # we can update the size of the instance and the allocation index of
        # the sequence resource
        s.size = s.Instruction.usage()
        
        return retval

    def _convert_length(self, 
                        length: Union[float, Symbol, Operation]) -> Union[int, Symbol, Operation]:
        """
        Convert a length parameter into a number of cycles. 

        When a `float` is provided, this is interpreted as a number of seconds.
        When a sequencer source is provided, no conversion is performed; it is 
        assumed that the source contains the length in units of cycles.
        """
        
        if np.issubdtype(type(length), float):
            return self.seconds_to_cycles(length)

        if isinstance(length, self.sequencer().Register):
            # Do nothing, registers can be passed directly into the synchronizer
            logger.debug(f"Using indeterminate length on channel {channel} from {length}")
            return length

        if isinstance(length, self.sequencer().DSP):
            # Need to be more cautious, but is acceptable
            logger.warning(f"Using indeterminate length from {length} on channel {channel};"
                            f" ensure that the DSP is not automatically updating,"
                            f" as this can lead undefined behavior when the DSP"
                            f" value is reused during alignment.")
            return length

        if isinstance(length, Symbol):
            if np.issubdtype(length.value_type(), float):
                return Operation(Acadia.seconds_to_cycles, self, length)

            if np.issubdtype(length.value_type(), int) or length.value_type() in [np.int32, np.uint32]:
                return length

            raise TypeError(f"Symbolic length must use either"
                            f" int or float for a value type;"
                            f" found {length.value_type()}")

        if isinstance(length, Operation):
            logger.debug(f"Found length derived from an Operation;"
                        f" assuming that the result is in units of cycles.")
            return length
        
        raise TypeError(f"Invalid type for length conversion: {type(length)}")
    
    def delay_times_to_counter_values(self, 
                                    t: np.ndarray, 
                                    waveform_memory: Union[WaveformMemory, None] = None,
                                    waveform_channel: Union[Channel, str, None] = None) -> np.ndarray:
        """
        Calculates counter values for sequencer DSPs for the design pattern of 
        loading the DSP with a counter value, playing a waveform, waiting some 
        amount by starting the DSP decrementing and waiting for it to reach 
        zero, and then playing another waveform.
        After converting to cycles, the time values need to be offset to account 
        for the overhead of configuring the DSP and the synchronizer(s), so this
        function computes the values that should be loaded into the DSP. 

        If the sequence involves playing a second pulse on the same channel once 
        the delay is complete, there is a minimum time in between the first 
        pulse finishing and the second pulse starting so that the DMA has ample
        time to retrieve the descriptor for the second pulse. This requires that 
        the command to the DMA be pushed into the FIFO after it stops running, and
        then with the 4 cycles of retrieval time, the minimum delay is 5 cycles.

        This minimum delay only applies if the second pulse is on the same channel
        and if the delay amount is comparable to the length of the first pulse; if
        the second pulse is far in the future, on another channel, or is 
        non-existent, this condition may be safely ignored. However, this condition
        may be automatically checked by providing the waveform memory for the first
        pulse in the ``waveform_memory`` parameter and the channel it's played on in
        the ``waveform_channel`` parameter.
        """

        # We need to take into account the few-cycle overhead associated with 
        # the counter and synchronizers
        # From system calibrations using very short pulses, we know that using a 
        # delay count of 2 yields a 60 ns interval between the starting points 
        # of the two pulses, and that this is the minimum counter value we can 
        # use. 

        # First, convert all the time values into cycles
        delay_cycles = self.seconds_to_cycles(t)

        # TODO: Confirm this number still applies as of v8, it's likely shorter now
        # Subtract off the 50 ns (10 cycle) offset, so that a delay of 60 ns 
        # corresponds to a count value of 2
        dsp_count_values = delay_cycles - 10 
        amin = np.argmin(dsp_count_values)
        if dsp_count_values[amin] < 2:
            raise ValueError(f"Counter value {dsp_count_values[amin]}"
                            f" for time {t[amin]} is too small")

        # Now, we need to make sure that the delay is long enough so that the 
        # second pulse starts at least 5 cycles after the first one
        # We can do this by comparing the length of the delay to the length
        # of the first pulse, and if the length of the delay is longer than
        # the length of the pulse + 5, we don't have to do anything
        # If there's no second pulse on this channel or it's known to start 
        # way in the future, this can be omitted
        if waveform_memory is None:
            if waveform_channel is not None:
                raise ValueError(f"waveform_channel must be None if waveform_memory is None.")
        else:
            if waveform_channel is None:
                raise ValueError(f"Must provide waveform channel when calculating waveform memory length in cycles.")

            waveform_length_cycles = waveform_memory.nbytes // waveform_channel.interface_width_bytes

            # TODO: Confirm that this still applies for v9, it's likely shorter now
            if delay_cycles[amin] < waveform_length_cycles + 5:
                raise ValueError(f"Delay is too short for separating two waveforms on"
                                f" the same channel using a dynamic delay; first"
                                f" waveform is {waveform_length_cycles} cycles,"
                                f" but requested a delay of {delay_cycles[amin]}")

        return dsp_count_values

    def seconds_to_cycles(self, 
                            t: Union[float, np.ndarray], 
                            rounding_raise: bool = True, 
                            eps: float = 1e-6) -> Union[np.int32, np.ndarray]:
        """
        Convert a float or array of floats into integer numbers of sequencer cycles.
        The parameter ``rounding_raise` determines the behavior when a provided time 
        does not equal an integer number of cycles exactly. When ``True``,
        an exception is raised if any number of calculated cycles is more than 
        ``eps`` away from the nearest integer. When ``False``, 
        all values are blindly rounded to the nearest integer.
        """

        input_type = t.dtype if isinstance(t, np.ndarray) else type(t)

        if not np.issubdtype(input_type, float):
            raise TypeError(f"Input to seconds_to_cycles must be a float or numpy array of floats;"
                            f" received {input_type}")

        cycles = t * self.sequencer_clock_frequency()
        rounded = np.rint(cycles).astype(np.uint32)
        
        if rounding_raise:
            violating_indices = np.argwhere(np.abs(rounded - cycles) > eps)
            if violating_indices.shape[0] > 0:
                if isinstance(t, float):
                    raise ValueError(f"The following value does not equate to an integer number of cycles:"
                                    f" {t} (cycles: {cycles})")
                else:
                    violating_values = [t[tuple(violating_indices[i,:])] for i in range(violating_indices.shape[0])]
                    violating_cycles = [cycles[tuple(violating_indices[i,:])] for i in range(violating_indices.shape[0])]
                    violating_strings = [f"{v} ({c} cycles)" for v,c in zip(violating_values, violating_cycles)]
                    raise ValueError(f"The following values do not equate to an integer number of cycles:"
                                    f" {', '.join(violating_strings)}")

        return rounded
    
    @staticmethod
    def sequencer_dma_instruction_simplifier(instruction) -> bool:
        """
        This function should be provided as a simplifier function
        to any STP instructions that may need to be removed due to
        dwell optimization. At assembly time, this will check
        whether the imm2 field of the instruction evaluates to -1, and
        if so, it will return ``True`` to indicate that the instruction
        should be replaced with a NOP.
        """
        imm2 = instruction.imm2
        if (np.issubdtype(type(imm2), int) or isinstance(imm2, (np.uint32, np.int32))) and imm2 == -1:
            return True
        if isinstance(imm2, (Symbol, Operation)) and imm2.value() == -1:
            return True

        return False    
    

    # DMA scheduling methods   
    @requires_sequencer
    def schedule_dac_waveform(self, 
                        channel: Channel,
                        waveform: WaveformMemory, 
                        flag: bool = False,
                        stretch_length: Union[float, Symbol, Operation] = None,
                        stretch_length_is_minus_one: bool = False):
        """
        Schedule a waveform on a DAC channel's DMA.

        The channel to stream is inferred from the provided WaveformMemory object.

        The waveform can be optionally "stretched". Stretching refers to playing the first half of a waveform,
        then repeating only the sample in the middle for some length of time,
        then playing the second half. This creates a "flat top" on the
        signal. When this is not ``None``, three DMA commands are generated,
        corresponding to the sequence described above. 
        
        In reality, the DMA doesn't repeat the sample in the middle, it 
        parks at the memory address in the middle of the waveform. Because the 
        waveform memory issues multiple samples per cycle, it's actually a 
        sequence of a few samples that are repeated. It's assumed that the 
        waveform memory has been correctly populated so as to produce the 
        correct behavior.
        
        :param waveform: Signal to stream
        :type waveform: :class:`WaveformMemory`
        :param flag: The value of the DMA flag output for the DMA command(s) 
            generated.
        :type flag: bool
        :param stretch_length: Length of time added to waveform; see :meth:`_convert_length` for details.
        :type stretch_length: float, Symbol, Operation, Register, DSP
        :param stretch_length_is_minus_one: If ``True``, the provided length is understood 
            to be one less than the actual length to be included in the command. 
        :type stretch_length_is_minus_one: bool
        """

        if not isinstance(stretch_length_is_minus_one, bool):
            raise TypeError(f"In schedule_waveform, stretch_length_is_minus_one must be a bool"
                            f" (received {type(stretch_length_is_minus_one)})")

        word_address = waveform._resource._resource_id // channel.interface_width_bytes
        length_cycles = waveform.nbytes // channel.interface_width_bytes

        if stretch_length is None:
            # Notify the synchronizer, which will add the DMA command for us
            DMASynchronizer.add({
                "function": DMASynchronizer.ARBITRARY, 
                "self": self, 
                "args": (), 
                "kwargs": {
                    "channel": channel, 
                    "length": length_cycles, 
                    "address": word_address,
                    "flag": flag},
                "retval": None})

            logger.debug(f"Scheduled arbitrary waveform on channel"
                            f" {channel} of length {length_cycles}"
                            f" at address {word_address} with flag {flag}")

            return

        stretch_length_cycles = self._convert_length(stretch_length)

        DMASynchronizer.add({
            "function": DMASynchronizer.ARBITRARY, 
            "self": self, 
            "args": (), 
            "kwargs": {
                "channel": channel, 
                "length": length_cycles // 2, 
                "address": word_address,
                "flag": flag},
            "retval": None})

        DMASynchronizer.add({
            "function": DMASynchronizer.CONSTANT_CONTINUED, 
            "self": self, 
            "args": (), 
            "kwargs": {
                "channel": channel, 
                "length": stretch_length_cycles,
                "length_is_minus_one": stretch_length_is_minus_one,
                "flag": flag},
            "retval": None})

        # If the waveform has an odd number of samples, then the second arbitrary
        # part will be the same length as the first arbitrary part, and is equal to
        # (length_cycles - 1) / 2 = length_cycles // 2 = (length_cycles - 1) // 2 
        # (these equalties are only valid because length_cycles is odd)
        # If it has an even number of samples, then the second arbitrary part
        # has one less sample than the first, and is equal to 
        # (length_cycles // 2) - 1 = (length_cycles - 1) // 2
        # (this equality is only valid because length_cycles is even)
        DMASynchronizer.add({
            "function": DMASynchronizer.ARBITRARY_CONTINUED, 
            "self": self, 
            "args": (), 
            "kwargs": {
                "channel": channel, 
                "length": (length_cycles - 1) // 2,
                "flag": flag},
            "retval": None})

        logger.debug(f"Scheduled stretched waveform on channel"
                        f" {channel} with first arbitrary part lasting"
                        f" {length_cycles // 2} cycles, a stretch length of"
                        f" {stretch_length} ({stretch_length_cycles} cycles),"
                        f" and a second arbitrary part lasting"
                        f" {(length_cycles - 1) // 2} cycles. Flag {flag}")

    @requires_sequencer
    def schedule_direct(self, 
                        channel: Union[Channel, str], 
                        command_source,
                        flag: bool = False):
        """
        Schedules a DMA command constructed elsewhere.

        For certain kinds of dynamic sequences, it's desirable to be able to play a pulse
        chosen at runtime. Therefore, we need to be able to fetch a DMA command from a source
        and issue it to the DMA without knowing what its fields contain. That is, we fetch a word
        of data from some source assuming that it was assembled properly into a DMA command, and 
        we write it directly to the DMA FIFO.  
        """
        DMASynchronizer.add({
            "function": DMASynchronizer.DIRECT, 
            "self": self, 
            "args": (), 
            "kwargs": {
                "channel": channel, 
                "command": command_source,
                "flag": flag},
            "retval": None})

    @requires_sequencer
    def schedule_dwell(self,
                        channel: Union[Channel, str, None] = None,
                        length: Union[float, Symbol, Operation] = None,
                        length_is_minus_one: bool = False,
                        flag: bool = False) -> None:
        """
        Schedule a dwell on a channel's DMA.

        :param channel: Channel to stream
        :type channel: :class:`Channel`
        :param length: Length of dwell; see :meth:`_convert_length` for details.
        :type length: float, Symbol, Operation, Register, DSP
        :param length_is_minus_one: If ``True``, the provided length is understood 
            to be one less than the actual length to be included in the command. 
        :type length_is_minus_one: bool
        """

        length_cycles = self._convert_length(length)

        DMASynchronizer.add({
            "function": DMASynchronizer.DWELL, 
            "self": self, 
            "args": (), 
            "kwargs": {
                "channel": self.channel(channel), 
                "length": length_cycles,
                "length_is_minus_one": length_is_minus_one,
                "flag": flag},
            "retval": None})
        
    @requires_sequencer
    def schedule_adc_stream(self, 
                            configuration_or_channel: Union[StreamConfiguration, Channel], 
                            length: Union[float, Symbol, Operation],
                            length_is_minus_one: bool = False,
                            flag: bool = False) -> None:
        """
        Stream data from an ADC into a module in the stream processing path. 

        :param configuration: Stream configuration to use
        :type configuration: :class:`StreamConfiguration`
        :param length: Length of stream; see :meth:`_convert_length` for details.
        :type length: float, Symbol, Operation, Register, DSP
        :param length_is_minus_one: If ``True``, the provided length is understood 
            to be one less than the actual length to be included in the command. 
        :type length_is_minus_one: bool
        :param flag: The flag signal for the DMA stream
        """

        # Validate parameters
        if isinstance(configuration_or_channel, StreamConfiguration):
            if not isinstance(configuration_or_channel.input_source, Channel):
                raise TypeError(f"Must use a StreamConfiguration with an ADC channel input;"
                                f" received {configuration_or_channel.input_source}")

            channel = configuration_or_channel.input_source

        elif isinstance(configuration_or_channel, Channel):
            channel = configuration_or_channel

        else:
            raise TypeError(f"Received invalid type for ADC stream source"
                            f" (received type {type(configuration_or_channel)})")

        length_cycles = self._convert_length(length)
        
        DMASynchronizer.add({
            "function": DMASynchronizer.CONSTANT_CONTINUED, 
            "self": self, 
            "args": (), 
            "kwargs": {
                "channel": channel, 
                "length": length_cycles, 
                "length_is_minus_one": length_is_minus_one,
                "flag": flag},
            "retval": None})

    def barrier(self):
        """
        Insert a synchronization barrier. When a barrier is inserted in a 
        synchronization block, the maximum length of all actions before the
        barrier defines the time at which the barrier is inserted. Delays are
        then inserted for every channel that has an action after the barrier
        so that they start at the time of the barrier.
        """
        
        # Just notify the synchronizer
        DMASynchronizer.add({
            "function": DMASynchronizer.BARRIER, 
            "self": self, 
            "args": (), 
            "kwargs": {},
            "retval": None})


    # CMACC methods

    @requires_sequencer
    def assign_cmacc_kernel(self,
                            configuration: StreamConfiguration,
                            kernel: Union[np.ndarray, float, None, WaveformMemory] = None,
                            kernel_type = None) -> WaveformMemory:
        """
        Configure a CMACC to use kernel and allocate memory in the CMACC kernel 
        memory if not already allocated.
        
        The CMACC kernel pointer start and end register will be written so that 
        the CMACC uses a kernel determined by the ``kernel`` parameter: 
        
        - If this is a numpy array, its shape information 
            is used in order to determine the size of the kernel. A new kernel 
            memory object is allocated and returned. 
            
        - If this is a WaveformMemory whose region is the kernel memory for the source Channel, 
            no new kernel will be allocated.
            
        - If this is a WaveformMemory whose region is not the kernel memory 
            for the source Channel, a new kernel will be allocated with a
            matching number of samples. 
            
        - If this is a float, this should be the length in seconds of a new kernel 
            to be allocated. 
            
        - If ``None``, a single-element kernel is newly allocated to allow for 
            boxcar accumulation. 

        :returns: The kernel assigned, which may or may not be newly allocated.
        :rtype: WaveformMemory
        """

        # Determine whether we need to allocate a new kernel or not
        if isinstance(kernel, WaveformMemory) and isinstance(kernel._resource, kernel_type):
            # We already have a kernel and we're good to go, don't allocate a new one
            kernel_length_elements = kernel.size
            logger.debug(f"Using already-allocated kernel WaveformMemory of length"
                        f" {kernel_length_elements} samples")

        else:
            # We don't already have a kernel, so we need to allocate one
            # Figure out how much memory to allocate for the kernel
            if kernel is None:
                # Boxcar kernel
                kernel_length_elements = 1
                logger.debug(f"Allocated boxcar kernel (1 sample)")
            elif np.issubdtype(type(kernel), float):
                # Use a length in seconds given by kernel
                kernel_length_elements = self.seconds_to_cycles(kernel)
                logger.debug(f"Allocated kernel for {kernel} seconds"
                                f" ({kernel_length_elements} samples)")
            elif isinstance(kernel, (np.ndarray, WaveformMemory)):
                # Allocate enough space to store the numpy array (after converting to samples)
                kernel_length_elements = kernel.size
                logger.debug(f"Allocated kernel to match existing array with"
                                f" {kernel_length_elements} samples")
            else:
                raise TypeError(f"Invalid type for specifying CMACC kernel"
                                f" (received {type(kernel)})")

            kernel = WaveformMemory(shape=kernel_length_elements, 
                                    dtype="<i2", 
                                    resource_allocator=kernel_type)

        registers = self._firmware.sequencer_bus_decoder[f"module{configuration.input_switch_slave}_registers"].address().value()

        # resource id is the byte offset of the memory segment within its region 
        kernel_index = kernel._resource._resource_id // (2*kernel.itemsize) 

        # Set the kernel start and end addresses
        kernel_reg = kernel_index | ((kernel_index + kernel_length_elements - 1) << 16)
        kernel_reg &= 0xFFFFFFFF
        self.sequencer().bus_write(address=registers+1, data=kernel_reg)

        return kernel

    @requires_sequencer
    def assign_cmacc_preload(self, 
                            configuration: StreamConfiguration, 
                            value: Union[int,tuple[int]] = 0) -> None:
        """
        Load a value into the preload register of the given CMACC.

        :param configuration: Stream configuration for the CMACC
        :type configuration: StreamConfiguration
        :param value: Value to write to the preload register(s). 
            Real integer or tuple of (real, imag)
        :type value: int or tuple of int
        """
        if configuration.module != "cmacc":
            raise TypeError(f"The StreamConfiguration provided to"
                            f" assign_cmacc_preload must represent a"
                            f" CMACC module (received configuration for module"
                            f" type {configuration.module})")

        if isinstance(value, int):
            value = (value, 0)
        
        module_name = f"module{configuration.input_switch_slave}_registers"    
        registers = self._firmware.sequencer_bus_decoder[module_name].address().value()
        self.sequencer().bus_write(address=registers+4, data=value[0])
        self.sequencer().bus_write(address=registers+5, data=value[1])


    @requires_sequencer
    def configure_cmacc(self, 
                        configuration: StreamConfiguration,
                        kernel_pointer_load: bool = True,
                        arm_preload: bool = True,
                        accumulator_update_mode: Literal["none", "after_arm", "after_kernel_start"] = "none",
                        latch_update_mode: Literal["none", "last", "kernel", "all"] = "none",
                        stream_update_mode: Literal["none", "last", "kernel", "all"] = "none",
                        use_upper_data: bool = False,
                        reset_stream_fifo: bool = False,
                        reset_module: bool = False) -> StreamConfiguration:
        """
        Configure the CMACC by writing to its control register. 
        
        See the Acadia manual for detailed descriptions of the functionality 
        underlying each of the bitfields in the control register.

        :param kernel_pointer_load: If `True`, the kernel pointer is assigned 
            to the value in the kernel pointer start address register
        :type kernel_pointer_load: bool
        :param arm_preload: If `True`, the preload logic is armed
        :type arm_preload: bool
        :param accumulator_update_mode: Accumulator update mode; see manual 
            for details.
        :type accumulator_update_mode: str
        :param latch_update_mode: Latch update mode; see manual for details.
        :type latch_update_mode: str
        :param stream_update_mode: Stream update mode; see manual for details.
        :type stream_update_mode: str
        :param use_upper_data: Data precision select; see manual for details.
        :type use_upper_data: bool
        :param reset_stream_fifo: If `True`, the FIFO that buffers the output
            stream will be reset
        :type reset_stream_fifo: bool
        :param reset_module: If `True`, the CMACC internal logic will be reset
        :type reset_module: bool

        :return: The stream configuration used
        :rtype: :class:`StreamConfiguration`
        """
        
        registers = self._firmware.sequencer_bus_decoder[f"module{configuration.input_switch_slave}_registers"].address().value()
            
        control_reg = 0

        if accumulator_update_mode == "none":
            pass
        elif accumulator_update_mode == "after_arm":
            control_reg |= (1 << 18)
        elif accumulator_update_mode == "after_kernel_start":
            control_reg |= (2 << 18)
        else:
            raise ValueError(f"Invalid CMACC accumulator update mode {accumulator_update_mode}")

        if latch_update_mode == "none":
            pass
        elif latch_update_mode == "last":
            control_reg |= (1 << 20)
        elif latch_update_mode == "kernel":
            control_reg |= (2 << 20)
        elif latch_update_mode == "all":
            control_reg |= (3 << 20)
        else:
            raise ValueError(f"Invalid CMACC latch update mode {latch_update_mode}")

        if stream_update_mode == "none":
            pass
        elif stream_update_mode == "last":
            control_reg |= (1 << 27)
        elif stream_update_mode == "kernel":
            control_reg |= (2 << 27)
        elif stream_update_mode == "all":
            control_reg |= (3 << 20)
        else:
            raise ValueError(f"Invalid CMACC stream update mode {stream_update_mode}")

        if use_upper_data:
            control_reg |= (1 << 25)

        if arm_preload:
            control_reg |= (1 << 26)

        if kernel_pointer_load:
            control_reg |= (1 << 16)

        if reset_stream_fifo:
            control_reg |= (1 << 30)

        if reset_module:
            control_reg |= (1 << 31)
            
        logger.debug(f"Configured CMACC using control register value of"
                        f" 0x{control_reg:08X}")
        self.sequencer().bus_write(address=registers, data=control_reg)

        return configuration
        
    
    @requires_sequencer
    def cmacc_latch_valid(self, configuration: StreamConfiguration):
        """
        Create a condition to check whether the CMACC latch value is valid.

        :param configuration: Configuration whose CMACC should be checked
        :type configuration: :class:`StreamConfiguration`
        :return: A condition for checking whether the CMACC latch is valid.
        """
        if not isinstance(configuration.module_resource, 
                            self._stream_module_resources["cmacc"]):
            raise TypeError(f"CMACC completion can only be checked for stream" 
                            f" configurations that drive CMACC modules"
                            f" (found module resource type"
                            f" {type(configuration.module_resource)})")
            
        module_name = f"module{configuration.input_switch_slave}_registers"
        registers = self._firmware.sequencer_bus_decoder[module_name].address().value()
        
        return self.sequencer().bus_read(registers, 
                                            latency=self._bus_latency(module_name)) & (1 << 22)
        
    @requires_sequencer
    def cmacc_get_quadrant(self, 
                            configuration: StreamConfiguration, 
                            wait_for_completion: bool = True):
        """
        Get the quadrant of the CMACC value. By default, we'll wait for the 
        CMACC value to be available and then return the quadrant information
        in a way which optimizes latency (because the bus address for 
        checking completion is the same for checking quadrant, we don't need
        to incur the bus latency overhead a second time). Otherwise, a regular
        bus read will be performed with all typical latency overheads.
        
        A different constant is returned depending on the quadrant; refer to
        the constants Acadia.CMACC_QUADRANT_1/2/3/4 for their values.
        """
        
        if wait_for_completion:
            with self.sequencer().repeat_until(self.cmacc_latch_valid(configuration)):
                pass
            
        module_name = f"module{configuration.input_switch_slave}_registers"    
        registers = self._firmware.sequencer_bus_decoder[module_name].address().value()
        latency = 0 if wait_for_completion else self._bus_latency(module_name)
        value = self.sequencer().bus_read(registers, latency=latency)
        return value & ((1 << 24) | (1 << 23))
    
    @requires_sequencer
    def cmacc_get_quadrature(self, 
                            configuration: StreamConfiguration, 
                            wait_for_completion: bool = True,
                            imag=False):
        """
        Get a quadrature of the CMACC latch. 
        """
        
        if wait_for_completion:
            with self.sequencer().repeat_until(self.cmacc_latch_valid(configuration)):
                pass
            
        module_name = f"module{configuration.input_switch_slave}_registers"    
        registers = self._firmware.sequencer_bus_decoder[module_name].address().value()
        latency = 0 if wait_for_completion else self._bus_latency(module_name)
        return self.sequencer().bus_read(registers+2+imag, latency=latency)

    # Functions for interacting with streams

    @requires_sequencer
    def stream_memory(self, 
                        configuration: Union[StreamConfiguration, Channel], 
                        input: Any) -> None:
        """
        Stream data from memory into a module in the stream processing path. 

        :param configuration: Stream configuration to use
        :type configuration: :class:`StreamConfiguration`
        :param input: The memory to be streamed as the input to the stream 
            processing path
        :type input: :class:`WaveformMemory`
        """

        # Validate parameters
        if not isinstance(configuration, StreamConfiguration):
            raise TypeError(f"Received invalid type for stream configuration"
                            f" (received type {type(configuration)})")

        if isinstance(configuration.input_source, Channel):
            if memory_input is not None:
                raise TypeError(f"Cannot provide a memory input when using stream"
                                " configurations with Channel inputs")

        self._command_datamover(f"input{configuration.input_switch_master}_datamover", 
                                memory_input.byte_address,
                                memory_input.nbytes)


    @requires_sequencer
    def write_stream(self, 
                    configuration: StreamConfiguration, 
                    dst: WaveformMemory, 
                    size: Union[int, Source, None] = None,
                    offset: Union[int, Source, None] = None) -> None:
        """
        Use a stream processing module's DataMover to write data from a stream
        into memory.

        :param configuration: Stream configuration to use
        :type configuration: :class:`StreamConfiguration`
        :param dst: Data destination
        :type dst: :class:`WaveformMemory`
        :param size: Size of write in bytes. If `None`, it will 
            default to the size of `dst`.
        :type size: int, Register, DSP
        :param offset: Offset within `dst` at which the stream will be written.
        :type offset: int, Register, DSP
        """

        if size is None:
            if offset is not None:
                raise ValueError(f"Use of an offset is not allowed when matching"
                                f" stream size to destination size."
                                f" (found offset {offset}).")

            size = dst.nbytes
            logger.debug(f"Inferring stream output size from destination ({size} bytes)")
        elif np.issubdtype(type(size), int) or isinstance(size, (np.uint32, np.int32)):
            if size <= 0:
                raise ValueError(f"Received invalid output size: {size}")

            if size == dst.nbytes and offset is not None:
                # Is this redundant?
                raise ValueError("Detected an output size chosen to fill a destination memory"
                                " with a non-None offset.")
                        
            if size > dst.nbytes:
                raise ValueError(f"Stream output size ({size} bytes)"
                                f" exceeds destination size ({dst.nbytes} bytes)")

            logger.debug(f"Using provided stream output size of {size} bytes")
        else:
            raise ValueError(f"Received object of invalid type for"
                            f" size: {type(size)}")

        if offset is None:
            offset = 0
        elif np.issubdtype(type(offset), int) or isinstance(offset, (np.uint32, np.int32)):
            if offset < 0:
                raise ValueError(f"Received invalid offset: {offset}")
            logger.debug(f"Using output offset of {offset} bytes")
        elif isinstance(offset, (self.sequencer().Register, self.sequencer().DSP)):
            logger.debug(f"Using indeterminate stream offset {offset}")

        self._command_datamover(configuration.output_datamover(), 
                                dst.byte_address + offset,
                                size)

    @requires_sequencer
    def reset_all_streams(self):
        for idx,module_dict in enumerate(self._firmware["stream_processing_path"]["modules"]):
            address = self._firmware.sequencer_bus_decoder[f"module{idx}_s2mm_datamover_controller"].address().value()
            self.sequencer().bus_write(address=address+2, data=0x80000000)
            
            # Reset the module
            if module_dict["kind"] == "adder":
                address = self._firmware.sequencer_bus_decoder[f"module{idx}_registers"].address().value()
                self.sequencer().bus_write(address=address, data=(1 << 2))
            elif module_dict["kind"] == "dsp":
                address = self._firmware.sequencer_bus_decoder[f"module{idx}_registers"].address().value()
                self.sequencer().bus_write(address=address, data=(1 << 4))
            elif module_dict["kind"] == "cmacc":
                addlress = self._firmware.sequencer_bus_decoder[f"module{idx}_registers"].address().value() + 2
                self.sequencer().bus_write(address=address, data=(1 << 24))

        for i in range(20):
            self.sequencer().nop()
        
    @requires_sequencer
    def stream_reset(self, configuration: StreamConfiguration = None):
        """
        Reset the datamover controller, module, and any associated FIFOs.
        """
        # Reset the DataMover controller
        if configuration is None: 
            configurations = self._stream_configurations
        else:
            configurations = [configuration]
            
        for cfg in configurations:
            address = self._firmware.sequencer_bus_decoder[f"{cfg.output_datamover()}_controller"].address().value()
            self.sequencer().bus_write(address=address+2, data=0x80000000)
            
            # Reset the module
            if cfg.module_resource.kind == "adder":
                address = self._firmware.sequencer_bus_decoder[f"module{cfg.input_switch_slave}_registers"].address().value()
                self.sequencer().bus_write(address=address, data=(1 << 2))
            elif cfg.module_resource.kind == "dsp":
                address = self._firmware.sequencer_bus_decoder[f"module{cfg.input_switch_slave}_registers"].address().value()
                self.sequencer().bus_write(address=address, data=(1 << 4))
            elif cfg.module_resource.kind == "cmacc":
                address = self._firmware.sequencer_bus_decoder[f"module{cfg.input_switch_slave}_registers"].address().value() + 2
                self.sequencer().bus_write(address=address, data=(1 << 24))

    @requires_sequencer
    def stream_count(self, configuration: StreamConfiguration):
        """
        Retrieve the number of status words produced for the DataMover in the 
        provided stream configuration.

        :param configuration: Configuration to check
        :type configuration: :class:`StreamConfiguration`
        """
        datamover_name = configuration.output_datamover() + "_controller"
        address = self._firmware.sequencer_bus_decoder[datamover_name].address().value() + 1
        return self._active_sequencer.bus_read(address, 
                                        comment=f"Writing bus address register to"
                                                f" retrieve status count for {datamover_name}",
                                        latency=self._bus_latency(datamover_name))
    
    @requires_sequencer
    def stream_total_bytes_transferred(self, configuration: StreamConfiguration):
        """
        Retrieve the number of status words produced for the DataMover in the 
        provided stream configuration.

        :param configuration: Configuration to check
        :type configuration: :class:`StreamConfiguration`
        """
        datamover_name = configuration.output_datamover() + "_controller"
        address = self._firmware.sequencer_bus_decoder[datamover_name].address().value() + 2
        return self.sequencer().bus_read(address, 
                                        comment=f"Writing bus address register to"
                                                f" retrieve status count for {datamover_name}",
                                        latency=self._bus_latency(datamover_name))  
    
    @requires_sequencer
    def stream_set_offset(self, configuration: StreamConfiguration, offset):
        """
        Apply an offset for a DataMover controller.
        """
        datamover_name = f"{configuration.output_datamover()}_controller"
        bus_address_base = self._firmware.sequencer_bus_decoder[datamover_name].address().value()
        self._active_sequencer.bus_write(address=bus_address_base+3, 
                                            data=offset,
                                            comment=f"Set offset for"
                                                    f" {datamover_name}")

    def request_stream_configuration(self, 
                                    input_source: Union[Channel, str, WaveformMemory, StreamConfiguration], 
                                    module: str) -> StreamConfiguration:
        """
        Request configuration parameters for a stream. Streams are uniquely 
        determined by their input source and by the module that processes them.
        The :class:`Acadia` object will store an internal list of all 
        :class:`StreamConfiguration` objects created with this method and will
        reuse them when an identical configuration is requested.
        
        :param input_source: The source of data driving the stream. If this is 
            a :class:`Channel` object (which must be an ADC), then the default
            behavior will depend on whether the specified ADC is directly 
            connected to the input switch. If a string, it is understood to
            specify the kind of input to request.
        :type input_source: :class:`Channel` or str
        :param module: The kind of stream processing module to use.".
        :type module: str
        """
        if isinstance(input_source, StreamConfiguration):
            if input_source.module != module:
                raise ValueError(f"Requested a StreamConfiguration for a"
                                f" {module} module but provided a source"
                                f" StreamConfiguration with module {input_source.module}")
            return input_source

        elif isinstance(input_source, WaveformMemory):
            input_source = "memory"

        elif isinstance(input_source, str):
            # Try to convert the string to a channel for use below
            try:
                input_source = self.channel(input_source)
            except:
                pass
        elif isinstance(input_source, Channel):
            pass
        else:
            raise TypeError(f"Requested stream configuration for input"
                            f" source with invalid type {type(input_source)}")

        logger.debug(f"Stream requested for input {input_source} with module type {module}")
        for cfg in self._stream_configurations:
            if cfg.input_source == input_source and cfg.module == module:
                logger.debug(f"Reusing existing configuration {cfg}")
                return cfg
            
        # Establish some hidden fields for mapping requested inputs and 
        # modules to internal switch port numbers
        input_resource = None
        module_resource = None
        adc_switch_master = None
        adc_switch_slave = None
        
        if isinstance(input_source, Channel):
            if input_source.is_dac:
                raise ValueError("Input source channels must be ADCs.")
            
            # We now need to determine which switch input port to use
            # First, check if the ADC is directly connected to the input switch
            name = f"ADC{input_source.num()}"
            if name in self._stream_input_resources:
                input_resource = self._stream_input_resources[name]()
            else:
                input_resource = self._stream_input_resources["ADC_switch"]()                
                adc_switch_slave = input_resource._resource_id
                
                # Figure out which master for the ADC switch it is
                adc_switch_inputs = list(range(self._firmware.NUM_ADCS))
                for inp in self._firmware["stream_processing_path"]["inputs"]:
                    if inp["kind"] == "ADC":
                        adc_switch_inputs.remove(inp["channel"])
                
                # This will raise an exception if it's not in the list
                adc_switch_master = adc_switch_inputs.index(input_source.num())
            
        elif isinstance(input_source, str):
            input_resource = self._stream_input_resources[input_source]()
            
        else:
            raise TypeError(f"Invalid type of input source ({type(input_source)})")
        
        input_switch_master = input_resource.switch_port()
        
        # Now determine which module to use
        if not isinstance(module, str):            
            raise TypeError(f"Invalid type for specifying module: {type(module)}")
        
        module_resource = self._stream_module_resources[module]()
        input_switch_slave = module_resource.switch_port()
        
        cfg = StreamConfiguration(input_source, 
                                    module, 
                                    input_resource, 
                                    module_resource, 
                                    adc_switch_master, 
                                    adc_switch_slave, 
                                    input_switch_master, 
                                    input_switch_slave)

        logger.debug(f"Allocated stream of type {module}, routing incoming data"
                    f" on input switch master {input_switch_master} to"
                    f" slave {input_switch_slave}.")
        if isinstance(input_source, Channel):
            logger.debug(f"ADC switch set to route incoming data on ADC"
                        f" master {adc_switch_master} (ADC {input_source.num()})"
                        f" to switch output {adc_switch_slave}")
        
        self._stream_configurations.append(cfg)
        
        return cfg

    # GPIO
    def gpio_read(self):
        """
        Read the value of the GPIO port. 
        """

        addr = self._firmware.sequencer_bus_decoder[f"gpio"].address().value()+2
        return self._active_sequencer.bus_read(addr, latency=self._bus_latency(f"gpio"))
        
    def gpio_write(self, data):
        """
        Write data to the GPIO port. 

        :param data: The value to write
        :type data: int
        """

        addr = self._firmware.sequencer_bus_decoder[f"gpio"].address().value()+1
        return self._active_sequencer.bus_write(address=addr, 
                                data=data,
                                comment=f"Write to GPIO port")

    def gpio_set_directions(self, directions):
        """
        Set the directions of the GPIO port. Each GPIO for which the direction 
        bit is cleared is an output.

        :param data: The value to write
        :type data: int
        """

        addr = self._firmware.sequencer_bus_decoder[f"gpio"].address().value()
        return self._active_sequencer.bus_write(address=addr, 
                                data=directions,
                                comment=f"Set GPIO directions")

    def _command_datamover(self, 
                            datamover_name: str, 
                            address: Union[int, Symbol], 
                            size: Union[int, Symbol], 
                            tag: int = 0xA, 
                            incr: bool = True,
                            write_misc: bool = True):
        """
        Configure a DataMover (either MM2S or S2MM).

        :param datamover_name: Name of the DataMover on the sequencer's 
            DataMover controller
        :type datamover_name: str
        :param address: Address for the AXI interface
        :type address: int
        :param size: Transfer size in bytes
        :type size: int
        :param tag: Numeric tag to use in command. Must be between 0 and 15 
            inclusive.
        :type tag: int, optional
        :param incr: If ``True``\, the AXI transaction is in INCR mode.
        :type incr: bool, optional
        :param write_misc: When `True`, the miscellaneous field register will be
            written. This can be omitted for repeated transfers with identical values
            for the miscellaneous fields and the address high bits.
        :type write_misc: bool, optional
        """
                
        transfer_type = int(incr) # INCR transaction
        transfer_eof = 0 # TLAST will arrive with the data
        transfer_tag = tag # Arbitrary value that will be included in the status word
        transfer_cache = 0 # not needed for now
        transfer_user = 0 # not needed for now

        misc_reg = ((transfer_user << 10) 
                    | (transfer_cache << 6) 
                    | (transfer_tag << 2) 
                    | (transfer_eof << 1) 
                    | (transfer_type << 0))
        
        # TODO: is there a way to get from the firmware config that the address bus is 40 bits rather than hardcode it?
        misc_reg |= ((address >> 32) & 0xFF) << 14

        # Configure the DataMover controller (the last bus write will 
        # push the complete command into the command FIFO)
        bus_address_base = self._firmware.sequencer_bus_decoder[f"{datamover_name}_controller"].address().value()
        self._active_sequencer.bus_write(address=bus_address_base+2, 
                                            data=misc_reg,
                                            comment=f"Misc configuration for DataMover"
                                                    f" {datamover_name}")
        self._active_sequencer.bus_write(address=bus_address_base+1, 
                            data=size,
                            comment=f"Transfer size for DataMover {datamover_name}")
        self._active_sequencer.bus_write(address=bus_address_base, 
                            data=(address & 0xFFFFFFFF),
                            comment=f"Address (and implicit dispatch) for DataMover {datamover_name}")
                


    # DMA interaction methods. These aren't synchronized; they're what the synchronizers will call
    
    def waveform_dma_command(self, waveform: WaveformMemory) -> Union[int, Symbol, Operation]:
        """
        Create the command word which, when issued to a DMA, will play the 
        provided waveform.

        :type waveform: WaveformMemory
        """

        if not isinstance(waveform, WaveformMemory):
            raise TypeError(f"Waveform must be of type WaveformMemory;"
                            f" received type {type(waveform)}")

        if type(waveform._resource) not in self.DACArray:
            raise TypeError(f"Waveform commands may only be generated for waveforms"
                            f" located in DAC waveform memory")

        channel = None
        for idx,array_type in enumerate(self.DACArray):
            if type(waveform._resource) == array_type:
                channel = self.DAC(idx)
                break

        if channel is None:
            raise ValueError(f"Could not locate channel type; something weird happened.")

        word_address = waveform._resource._resource_id // channel.interface_width_bytes
        length_cycles = waveform.nbytes // channel.interface_width_bytes
        command = (word_address << 16) | (length_cycles - 1)

        return command

    @requires_sequencer
    def command_dma(self, 
                    channel: Channel, 
                    command_type: Literal[0,1,2,3,"continued arbitrary","arbitrary","continued constant","dwell"] = "arbitrary",
                    flag: bool = False,
                    **kwargs) -> None:
        """
        Command a channel's DMA. The DMA has four different commands that it can process, 
        as provided by the ``command_type`` argument:

            - "continued arbitrary" instructs the DMA to increment its address register 
                for a given number of cycles. The initial address value is the current 
                value in the DMA's address register, allowing it to "continue" from a 
                previous command.
            - "arbitrary" instructs the DMA to first update its address register to a given value and 
                then increment its address output for a given number of cycles.
            - "continued constant" instructs the DMA to produce valid address outputs for a 
                given number of cycles without incrementing its address, creating a stream of 
                values at a constant address. The address used is the current value of the DMA
                address register.
            - "dwell" instructs the DMA to idle for a given number of cycles without 
                producing any valid output, acting effectively as a delay between 
                entries in the DMA FIFO.

        The arguments to the command depend on its type (when the "command" keyword is 
        not provided; see below for corresponding syntax). For "arbitrary" commands, 
        the keywords "address" and "length" must be provided. For all other commands, 
        "length" must be provided. The presence of any other keyword arguments than what
        the command requires raises an error.

        When the keyword "length" is provided, one may optionally specify a keyword 
        argument "length_is_minus_one"; if ``True``, the value of the "length" argument will be
        interpreted as containing one less than the true length of the command. This is 
        particularly useful for length arguments originating from real-time sources, such as cache, so
        as to not require the sequencer to subtract one before issuing the DMA command.

        As an alternative to the above keyword protocol, one may provide the raw value 
        to be written to the DMA register by providing
        the "command" keyword. When provided, the corresponding value is directly written to the DMA register
        for the provided command type with no further processing. The format of the 
        command argument depends on the command type:

            - For a "continued arbitrary" command, this is a 16-bit length in cycles. 
            
            - For an "arbitrary" command, the lower 16 bits are a length in cycles 
                and the upper 16 bits are a memory address in cycles.
            
            - For a "continued constant" command, this is a 32-bit length in cycles.
            
            - For a "dwell" command, this is a 32-bit length in cycles.

        :param channel: Physical channel to command.
        :type channel: :class:`Channel` or str
        :param flag: The value of the DMA flag output for the command
        :type flag: bool
        :param command_type: Type of command to issue to the DMA.
        "type command_type: str or int
        """

        channel = self.channel(channel)

        # Determine the command type
        if np.issubdtype(type(command_type), int) or isinstance(command_type, (np.uint32, np.int32)):
            if command_type not in [0,1,2,3]:
                raise ValueError(f"Invalid command type specifier: {command_type}")
        elif isinstance(command_type, str):
            if command_type == 'continued arbitrary':
                command_type = 0
            elif command_type == 'arbitrary':
                command_type = 1
            elif command_type == 'continued constant':
                command_type = 2
            elif command_type == 'dwell':
                command_type = 3
            else:
                raise ValueError(f"Invalid command type specifier: {command_type}")
        else:
            raise TypeError(f"Command type specifier for command_dma must either be"
                            f" str or int; received {type(command_type)}")

        # Parse keyword arguments
        # When "command" is provided, we can just write to the DMA regardless of what
        # command type it is
        if "command" in kwargs:
            if len(kwargs) != 1:
                raise KeyError(f"When \"command\" is specified as an argument to"
                                f" ``command_dma``, no others may be. Found keywords"
                                f" {list(kwargs.keys())}")
            command = kwargs["command"]
        else:
            # Arbitrary command, try to extract both required arguments
            if command_type == 1:
                if "address" not in kwargs:
                    raise KeyError(f"Address must be provided for arbitrary DMA command.")
                address = kwargs.pop("address")

            if "length" not in kwargs:
                raise KeyError(f"Length must be provided for DMA command.")

            length_is_minus_one = kwargs.pop("length_is_minus_one", False)

            if len(kwargs) != 1:
                raise KeyError(f"Extra keyword arguments found for command_dma: {list(kwargs.keys())}")

            length_minus_one = kwargs["length"] if length_is_minus_one else kwargs["length"]-1
            if command_type == 1:
                command = (address << 16) | length_minus_one
            else:
                command = length_minus_one
            
    
        dev_name = f'{"dac" if channel.is_dac else "adc"}{channel.num()}_dma'
        device = self._firmware.sequencer_bus_decoder[dev_name]

        if np.issubdtype(type(command), int) or isinstance(command, (np.uint32, np.int32)):
            command_string = f"{command:08X}"
        elif (isinstance(command, Symbol) and command.assigned) or (isinstance(command, Operation) and command.resolveable()):
            command_string = f"{command.value()} (resolved from {command})"
        else:
            command_string = f"{command}"

        self._active_sequencer.bus_write(
            address=device.address().value() + command_type + (4 if flag else 0),
            data=command, 
            simplifier=Compiler.sequencer_dma_instruction_simplifier,
            comment=f"Command DMA for {channel}, flag {flag}, type {command_type}: {command_string}")

    @requires_sequencer
    def channel_trigger(self, *channels):
        """
        Trigger the DMAs associated with the provided channels.

        :param channels: List of channels
        """
        mask = 0
        for channel in channels:
            mask |= 1 << (channel.num() if channel.is_dac else (channel.num() + 16))

        dma_trigger_device = self._firmware.sequencer_bus_decoder["dma_trigger_dataport"]
        self.sequencer().bus_write(address=dma_trigger_device.address().value(),
                                    data=mask,
                                    comment="DMA trigger")
        
    @requires_sequencer
    def channel_block(self, *channels):
        """
        Wait until the DMAs for the specified channels are not running.
        """
        mask = 0
        for channel in channels:
            mask |= (channel.num() if channel.is_dac else (channel.num() + 16))

        dma_running_device = self._firmware.sequencer_bus_decoder["dma_running_dataport"]
        dma_running = self.sequencer().bus_read(address=dma_running_device.address().value(),
                                                        latency=self._bus_latency("dma_running_dataport"))
        with self.sequencer().repeat_until(dma_running & mask == 0):
            pass
        
    @requires_sequencer
    def dma_reset(self, channel: Union[str, Channel]):
        """
        Reset the DMA associated with the provided channel
        """
        channel = self.channel(channel)
        dma_name = f"{'dac' if channel.is_dac else 'adc'}{channel.num()}_dma"
        dma_regs_address = self._firmware.sequencer_bus_decoder[dma_name].address().value() 
        self.sequencer().bus_write(address=dma_regs_address + (1 << 2),
                                    data=0x00000001,
                                    comment=f"Reset DMA {dma_name}")
        
    @requires_sequencer
    def dma_status(self, channel: Union[str, Channel]):
        """
        Retrieve the status information for the DMA associated with the provided channel.
        
        The result is a 32-bit word with the following bit flags:
            Bit 0: running
            Bit 1: FIFO empty
            Bit 2: FIFO full
            Bit 3: FIFO almost empty
            Bit 4: FIFO almost full

        :param channel: Channel to interrogate
        :type channel: :class:`Channel`
        """
        channel = self.channel(channel)
        dma_name = f'{"dac" if channel.is_dac else "adc"}{channel.num()}_dma'
        dma_regs_address = self._firmware.sequencer_bus_decoder[dma_name].address().value()
        bus_op = self.sequencer().bus_read(dma_regs_address, latency=self._bus_latency(dma_name))
        return bus_op

    @requires_sequencer
    def channel_is_fifo_empty(self, channel: Union[str, Channel]):
        """
        Check whether the FIFO for the provided channel's DMA is empty.

        :param channel: Channel to check
        :type channel: :class:`Channel`
        """
        # Mask away the irrelevant_bits
        return self.dma_status(channel) & (1 << 1) != 0

    @requires_sequencer
    def channel_is_fifo_full(self, channel: Union[str, Channel]):
        """
        Check whether the FIFO for the provided channel's DMA is full.

        :param channel: Channel to check
        :type channel: :class:`Channel`
        """
        # Mask away the irrelevant_bits
        return self.dma_status(channel) & (1 << 2) != 0

    @requires_sequencer
    def channel_is_fifo_almost_empty(self, channel: Union[str, Channel]):
        """
        Check whether the FIFO for the provided channel's DMA is almost empty.

        :param channel: Channel to check
        :type channel: :class:`Channel`
        """
        # Mask away the irrelevant_bits
        return self.dma_status(channel) & (1 << 3) != 0

    @requires_sequencer
    def channel_is_fifo_almost_full(self, channel: Union[str, Channel]):
        """
        Check whether the FIFO for the provided channel's DMA is almost full.

        :param channel: Channel to check
        :type channel: :class:`Channel`
        """
        # Mask away the irrelevant_bits
        return self.dma_status(channel) & (1 << 4) != 0
    
    @requires_sequencer
    def channels_running(self, *channels):
        """
        Create a condition that will determine whether the DMAs
        driving the given :class:`Channel`\s are running.

        :param channels: Channel(s) to check
        :type channels: list of :class:`Channel`
        """

        mask = 0
        for channel in channels:
            mask |= (channel.num() if channel.is_dac else (channel.num() + 16))
        
        bus_address = self._firmware.dma_running.address().value()

        return self.sequencer().bus_read(bus_address, 
                                        latency=self._bus_latency("dma_running_dataport"))

    # NCO functions
    def update_nco_frequency(self, channel: Channel, frequency: float):
        """
        Update the NCO frequency. If called in a Sequencer context, this will
        update the RFDC through the bus; otherwise, it will be updated via a
        driver call.

        :param channel: Channel to update
        :type channel: :class:`Channel`
        :param frequency: Frequency in Hz
        :type frequency: float
        """     
        
        frequency_word = channel.frequency_to_nco_word(frequency)
            
        frequency_base_reg = self._firmware.rfdc_rts_regs.address().value() + channel.num()*2
            
        if not channel.is_dac:
            frequency_base_reg += 16*2 
        self._active_sequencer.bus_write(address=frequency_base_reg, 
                        data=(frequency_word >> 16) & 0xFFFFFFFF,
                        comment="Write NCO frequency high bits")
        self._active_sequencer.bus_write(address=frequency_base_reg+1, 
                        data=frequency_word & 0xFFFF,
                        comment="Write NCO frequency low bits")

        RFDCSynchronizer.add({
            "function": RFDCSynchronizer.NCO_FREQUENCY, 
            "self": self, 
            "args": (channel,), 
            "kwargs": {},
            "retval": None})
    
    def update_nco_phase(self, channel: Channel, phase: float):
        """
        Set the NCO phase offset to the given value.

        :param phase: Phase in radians
        :type phase: float
        """
        phase_word = channel.phase_to_nco_word(phase)
        phase_reg = self._firmware.rfdc_rts_regs.address().value() + 0x40 + channel.num()
        
        if not channel.is_dac:
            phase_reg += 16
            
        self._active_sequencer.bus_write(address=phase_reg, 
                        data=phase_word & 0x0003FFFF,
                        comment=f"Write to NCO phase register for {channel}")

        RFDCSynchronizer.add({
            "function": RFDCSynchronizer.NCO_PHASE, 
            "self": self, 
            "args": (channel,), 
            "kwargs": {},
            "retval": None})

    def reset_nco_phase(self, channel: Channel):
        """
        Reset the value of the NCO phase accumulator.
        """
        
        # Do nothing, the synchronizer will set the bit in the register
        RFDCSynchronizer.add({
            "function": RFDCSynchronizer.NCO_PHASE_RESET, 
            "self": self, 
            "args": (channel,), 
            "kwargs": {},
            "retval": None})
            

    # Compile-time utilities
    def _bus_latency(self, port: str) -> int:
        """
        Get the latency for a port on the sequencer's bus, taking into account
        any pipelining configured in the firmware. This is the number of clock transitions 
        (NOT cycles) between the sequencer presenting an address on its bus address 
        signals and the data being available at the bus data input. 

        :param port: Bus port name. Must be the name of a master port on the sequencer bus decoder.
        :type port: str
        """

        if port not in self._firmware.sequencer_bus_decoder:
            raise ValueError(f"Unrecognized bus port {port}")

        # Initial latency of 1 because the bus address port is registered
        # That is, a completely combinational block connected to the bus port 
        # will drive MISO in the cycle after an instruction writing to the 
        # bus address register
        latency = 1

        # One cycle if the bus decoder itself has a pipelined MISO
        if self._firmware["sequencer_bus"]["decoder_pipeline_miso"]:
            latency += 1
        
        # Bus devices generally have their MISO driven in a synchronous process,
        # so this creates an effective read latency of 1
        # TODO: are there any that don't?
        latency += 1

        if port == "cache":
            # Add latency to compensate for any additional pipelining on the cache port
            latency += self._firmware["sequencer_cache_memory"]["bus_port_input_pipeline"]
            latency += self._firmware["sequencer_cache_memory"]["bus_port_output_pipeline"]

        # If the bus decoder has a pipeline stage for this device, add a stage
        if self._firmware.sequencer_bus_decoder.is_pipelined(port):
            latency += 1
            
        return latency

    def add_sequencer_latencies(self, sequencer):
        """
        Iterates through a compiled program and ensures that operations requiring
        manually-added latency are correctly buffered. Note that this will only work
        in situations where the compiler is able to determine that the relevant 
        resources are being modified, so it is encouraged for the user to verify
        the timings of expected procedures.

        :return: ``True`` if the program was modified, otherwise ``False``
        :rtype: bool
        """

        # If we used any DSP slices, we need to make sure that we add delays
        # to account for the computation latency
        # We'll do this by associating a counter with every DSP slice. When
        # a DSP slice has its CEP pin activated, the counter will get set to
        # the required latency amount and will decrement every cycle thereafter
        # (unless the CEP pin is pulsed again, in which case it is reset). 
        # When an instruction encountered that depends on the value of a given
        # DSP slice, if the counter for that slice is non-zero, that many NOPs
        # are added.
        # Note that we need to check the sources for an instruction for dependencies first, since a common 
        # programming pattern will be to use a DSP's value and pulse CEP in the same cycle
        # so that it's updated without an additional instruction. However, this can lead to undesired 
        # behavior; we need to avoid the situation where this function detects that an instruction depends 
        # on a DSP value but also modifies it, thereby trying to insert delays "between" the modification and 
        # dependency. 
        # We resolve this by checking for dependency first, inserting any required NOPs before the instruction, 
        # and THEN resetting the delay cycle counter for the instructions that come next. If we did this in the 
        # reverse order, the counter would be reset before inserting the NOPs, so every time we encountered this 
        # instruction it reset the counter first, detect the dependency, insert NOPs, and return. Then when the 
        # function is re-entered it will get up to the instruction, reset the counter again (even though NOPs were
        # already added, because we're erroneously resetting the counter before checking dependency), detect the 
        # dependency, try to add NOPs before the instruction, and repeat, leading to an infinite loop.
        
        dsp_cfg_latency = 2
        dsp_cep_latency = 1
        counts = {f"DSP{i}": 0 for i in range(8)}

        logger.debug(f"Adding latencies (program length {len(sequencer._compiled_program)})")
        
        for idx_instr,instr in enumerate(sequencer._compiled_program): 
            logger.debug(f"Checking instr. {idx_instr}\n"
                            f" - Initial counts: {list(counts.values())})\n"
                            f" - 1: {instr.src1} ({instr.src1.major}, {instr.src1.minor}) -> {instr.dest1}\n"
                            f" - 2: {instr.src2} ({instr.src2.major}, {instr.src2.minor}) -> {instr.dest2}\n") 
            # Decrement all counts to indicate that a cycle has passed
            for k in counts.keys():
                if counts[k] > 0:
                    counts[k] -= 1

            # As we go through the instruction's fields, we'll keep track of how many 
            # delay cycles we need to add BEFORE it so that all its dependencies are available
            # We'll keep track of the highest number of required cycles so that if there are multiple
            # dependencies, we only wait as long as we need to for them all to arrive, 
            # with the ones requiring fewer cycles arriving earlier than needed
            required_delay = 0
            for src,dest,imm in [(instr.src1, instr.dest1, instr.imm1), 
                                    (instr.src2, instr.dest2, instr.imm2)]:
                # Check the sources for dependencies on DSP values; 
                # have we waited a sufficient amount of time since the last time the DSP was modified?
                if src.major is Source.Major.DSP_P and counts[f"DSP{src.minor}"] > 0:
                    if instr.dsp_dependency_protection:
                        required_delay = max(required_delay, counts[f"DSP{src.minor}"])
                        logger.debug(f"Instruction depends on DSP P, new required delay: {required_delay}")
                    else:
                        logger.debug(f"Instruction depends on DSP P, but required delay"
                                        f" not updated due to dsp_dependency_protection=False")

                # If we're configuring a DSP CFG register, it's very likely 
                # that its CEP pin will be affected, so we'll reset the counter
                # just in case
                if dest is not None and dest.major is Destination.Major.DSP_CFG:
                    if instr.dsp_modification_protection:
                        logger.debug(f"Resetting dependency delay for {dest} due to DSP CFG update")
                        counts[f"DSP{dest.minor}"] = max(counts[f"DSP{dest.minor}"], dsp_cfg_latency)

                        # If a source of the operation we're configuring the DSP for
                        # depends on PCIN, it implicitly depends on the DSP below it.
                        involves_pcin = ((isinstance(src, DSPConfiguration) and "PCIN" in src.mode)
                            or (src.major is Source.Major.IMM 
                                and isinstance(imm, DSPConfiguration)
                                and "PCIN" in imm.mode))
                        if involves_pcin:
                            required_delay = max(required_delay, counts[f"DSP{dest.minor-1}"])
                            logger.debug(f"Configuration depends on DSP PCIN, new required delay: {required_delay}")
                    else:
                        logger.debug(f"Found instruction configuring DSP {dest},"
                                " but dependency delay not reset due to"
                                " dsp_modification_protection=False")

            # Insert NOPs if needed
            if required_delay > 0:
                logger.debug(f"Inserting {required_delay} NOPs for DSP dependencies")
                nops = []
                for i in range(required_delay):
                    nops.append(STP(comment=f"Pipeline latency for DSP{src.minor} ({i+1} / {required_delay})"))
                sequencer.insert_compiled_instructions(idx_instr, nops)
                return True

            # Now that we've added any potential delay that we need before the instruction,
            # reset counts for instructions that may come next
            if instr.dsp_cep is not None:
                if instr.dsp_modification_protection:
                    logger.debug(f"Resetting dependency delay for {instr.dsp_cep} due to DSP CEP pulse")
                    if isinstance(instr.dsp_cep, SequencerDatapathPort):
                        counts[f"DSP{instr.dsp_cep.minor}"] = max(counts[f"DSP{instr.dsp_cep.minor}"], dsp_cep_latency)
                    elif isinstance(instr.dsp_cep, int):
                        counts[f"DSP{instr.dsp_cep}"] = max(counts[f"DSP{instr.dsp_cep.minor}"], dsp_cep_latency)
                    else:
                        raise TypeError(f"DSP CEP field must be of type"
                                        f" `SequencerDatapathPort` or `int`;"
                                        f" received {instr.dsp_cep}.")
                else:
                    logger.debug(f"Found instruction with DSP CEP for {instr.dsp_cep},"
                                " but dependency delay not reset due to"
                                " dsp_modification_protection=False")

        return False
            
    def compile(self, sequence, overwrite: bool = False, output_directory: str = None):
        """
        Compiles the sequencer programs.
        """
        retval = self.sequence(sequence)
        
        for s in self._sequencer_type.instances:
            s.compile_all(overwrite)

            # Add necessary latencies until it can be confirmed that no more are
            # needed
            while self.add_sequencer_latencies(s):
                pass

        outfilename = os.path.join(output_directory, "compiled.log") if output_directory is not None else "compiled.log"
        with open(outfilename, "w") as outfile:
            outfile.write(self.sequencer_pprint())    

        return retval

    def assemble(self, output_directory: str = None) -> dict[str,list[int]]:
        """
        Assembles instruction memory for the sequencer and all DMAs. A dictionary
        is produced that contains the memory segments for all required memory and
        a byte offset within the region.
        """

        assembled = {}
            
        # Assemble the sequencer last so that if any DMA descriptors are resolved to have zero length,
        # the instruction driving them will be removed above
        num_sequencer_instructions = sum([len(s._compiled_program) for s in self._sequencer_type.instances])
        logger.debug(f"Assembling sequencer program with {num_sequencer_instructions} instructions")
                
        address = 0
        for s in self._sequencer_type.instances:
            assembled_bin = bytearray(len(s._compiled_program) * 16)
            key = f"seq@{address:08X}"
            for instr in s._compiled_program:
                assembled_bin[address : address+16] = instr.assemble()
                address += 16
            
            assembled[key] = hexlify(assembled_bin).decode("ascii")

        outfilename = os.path.join(output_directory, "assembled.log") if output_directory is not None else "assembled.log"
        with open(outfilename, "w") as outfile:
            json.dump(assembled, outfile, indent=0)
            
        return assembled
    
    
                        
    def assemble_simulation(self) -> str:
        """
        Identical to :meth:`assemble`, but creates a string for loading memory
        in Verilog testbenches connected to the Zynq Ultrascale AXI VIP.
        """
        sim_string = ""
        for s in self._sequencer_type.instances:
            for idx_instr,instr in enumerate(s._compiled_program):
                assembled = ''.join(reversed([f'{b:02X}' for b in instr.assemble()]))
                address = (s._resource_id + idx_instr)*16
                sim_string += f"acadia_tb.uut.ps.inst.write_data(32'h{address + self._firmware['sequencer_instruction_memory']['address']: X}, 16, 128'h{assembled}, resp);\n"
    
        return sim_string

    def sequencer_pprint(self) -> str:
        """
        :return: a "pretty" representation of the programs compiled
            for the sequencer
        :rtype: str
        """
        idx = 0
        output = ""
        for idx_seq,s in enumerate(self._sequencer_type.instances):
            output += f"---- Program {idx_seq} ----\n"
            for instr in s._compiled_program:
                output += f"{idx:04X}: {instr.pprint()}\n"
                idx += 1
            output += "\n"

        return output

    