// Mensajes del protocolo, leídos de los mismos .proto con los que se compila el programa.
import protobuf from 'protobufjs';
import messageProto from '../../libs/base/protos/message.proto?raw';
import rendezvousProto from '../../libs/hbb_common/protos/rendezvous.proto?raw';

const root = new protobuf.Root();
protobuf.parse(rendezvousProto, root, { keepCase: true });
protobuf.parse(messageProto, root, { keepCase: true });
root.resolveAll();

const T = (name: string) => root.lookupType('hbb.' + name);
export const Message = T('Message');
export const RendezvousMessage = T('RendezvousMessage');
export const IdPk = T('IdPk');

// Objeto plano con los nombres de campo del .proto (snake_case); los enums van por nombre.
export type Msg = Record<string, any>;

export function encode(type: protobuf.Type, obj: Msg): Uint8Array {
  return type.encode(type.fromObject(obj)).finish();
}

export function decode(type: protobuf.Type, bytes: Uint8Array): Msg {
  return type.toObject(type.decode(bytes), { enums: String, longs: Number, defaults: false, oneofs: true }) as Msg;
}
